"""Integration services (docs/02 §8): arrange-mode order persistence.

The card never writes backend state directly; it calls
``uninus_device_monitor_center.set_display_order`` and the entry options
carry the result. Writing goes through ``async_update_entry`` so the entry's
update listeners fire and the runtime/snapshot pick the new order up
without a reload (card re-render shows it immediately).
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .audit_store import render_csv, sha256_text
from .const import (
    CONF_DEVICE_ID,
    CONF_DISPLAY_ORDER,
    CONF_SERVICE_DAYS,
    CONF_SERVICE_ENTRY_ID,
    CONF_SERVICE_RULE_ID,
    CONF_SERVICE_SEVERITY,
    CONF_SERVICE_SUBENTRY_IDS,
    DOMAIN,
    MAX_AUDIT_RETENTION_DAYS,
    SERVICE_EXPORT_AUDIT,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
    SEVERITY_LEVELS,
    SUBENTRY_TYPE_DEVICE,
)

_LOGGER = logging.getLogger(__name__)

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_SUBENTRY_IDS): vol.All(cv.ensure_list, [cv.string]),
    }
)

TEST_ALERT_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_RULE_ID): cv.string,
    }
)

EXPORT_AUDIT_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Optional(CONF_DEVICE_ID): cv.string,
        vol.Optional(CONF_SERVICE_SEVERITY): vol.In(SEVERITY_LEVELS),
        vol.Optional(CONF_SERVICE_DAYS): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=MAX_AUDIT_RETENTION_DAYS)
        ),
    }
)


def _write_export(path: str, text: str) -> None:
    """Synchronous file write for the executor (mkdir + write + flush)."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def ordered_subentry_ids(entry: ConfigEntry, requested: list[str]) -> list[str]:
    """Filter requested ids to this entry's device subentries, keeping order.

    An EMPTY request resets to "no explicit order" (``[]`` — the snapshot
    then uses the stable default). Unknown or duplicate ids are dropped
    (logged); subentries missing from a non-empty request keep their stored
    relative order and are appended, so a partial list can never orphan a
    monitored device.
    """
    if not requested:
        return []
    known = [
        subentry.subentry_id
        for subentry in entry.subentries.values()
        if subentry.subentry_type == SUBENTRY_TYPE_DEVICE
    ]
    known_set = set(known)
    ordered: list[str] = []
    seen: set[str] = set()
    for subentry_id in requested:
        if subentry_id in known_set and subentry_id not in seen:
            seen.add(subentry_id)
            ordered.append(subentry_id)
    dropped = [item for item in requested if item not in seen]
    if dropped:
        _LOGGER.warning(
            "set_display_order: ignoring unknown or duplicate ids for %s: %s",
            entry.entry_id,
            dropped,
        )
    ordered.extend(subentry_id for subentry_id in known if subentry_id not in seen)
    return ordered


@callback
def async_register_services(hass: HomeAssistant) -> None:
    """Register the domain-level services (each idempotent)."""
    if not hass.services.has_service(DOMAIN, SERVICE_SET_DISPLAY_ORDER):

        async def handle_set_display_order(call: ServiceCall) -> None:
            entry_id = call.data[CONF_SERVICE_ENTRY_ID]
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                _LOGGER.error("set_display_order: unknown monitoring center %s", entry_id)
                return
            ordered = ordered_subentry_ids(entry, list(call.data[CONF_SERVICE_SUBENTRY_IDS]))
            options: dict[str, Any] = {**entry.options, CONF_DISPLAY_ORDER: ordered}
            hass.config_entries.async_update_entry(entry, options=options)

        hass.services.async_register(
            DOMAIN,
            SERVICE_SET_DISPLAY_ORDER,
            handle_set_display_order,
            schema=SERVICE_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_TEST_ALERT_RULE):

        async def handle_test_alert_rule(call: ServiceCall) -> None:
            """Fire one rule once through the real ServiceRegistry (docs/03 §3.2)."""
            entry_id = call.data[CONF_SERVICE_ENTRY_ID]
            rule_id = call.data[CONF_SERVICE_RULE_ID]
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                raise HomeAssistantError(f"unknown monitoring center {entry_id}")
            runtime = hass.data.get(DOMAIN, {}).get(entry_id)
            engine = getattr(runtime, "alert_engine", None) if runtime is not None else None
            if engine is None:
                raise HomeAssistantError(f"monitoring center {entry_id} is not loaded")
            await engine.test_rule(rule_id)

        hass.services.async_register(
            DOMAIN,
            SERVICE_TEST_ALERT_RULE,
            handle_test_alert_rule,
            schema=TEST_ALERT_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_EXPORT_AUDIT):

        async def handle_export_audit(call: ServiceCall) -> dict[str, Any]:
            """Query the ledger, write a canonical CSV, return its receipt.

            docs/03 §3.3: export_audit service → CSV. The receipt (path,
            record_count, sha256, byte_length) rides the service response so
            callers and tests can verify the export without reading the file.
            """
            entry_id = call.data[CONF_SERVICE_ENTRY_ID]
            entry = hass.config_entries.async_get_entry(entry_id)
            runtime = hass.data.get(DOMAIN, {}).get(entry_id)
            if entry is None or entry.domain != DOMAIN or runtime is None:
                raise HomeAssistantError(f"unknown monitoring center {entry_id}")
            ring = getattr(runtime, "audit_ring", None)
            if ring is None:
                raise HomeAssistantError(
                    f"monitoring center {entry_id} has no audit ledger"
                )
            rows = ring.query(
                device_id=call.data.get(CONF_DEVICE_ID),
                severity=call.data.get(CONF_SERVICE_SEVERITY),
                days=call.data.get(CONF_SERVICE_DAYS),
            )
            csv_text = render_csv(rows)
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            filename = f"audit_{entry_id}_{stamp}.csv"
            path = os.path.join(hass.config.path(DOMAIN, "exports"), filename)
            await hass.async_add_executor_job(_write_export, path, csv_text)
            _LOGGER.info(
                "audit export: %s (%d rows, sha256 %s)",
                path,
                len(rows),
                sha256_text(csv_text)[:12],
            )
            return {
                "path": path,
                "filename": filename,
                "record_count": len(rows),
                "sha256": sha256_text(csv_text),
                "byte_length": len(csv_text.encode("utf-8")),
            }

        hass.services.async_register(
            DOMAIN,
            SERVICE_EXPORT_AUDIT,
            handle_export_audit,
            schema=EXPORT_AUDIT_SCHEMA,
            supports_response=True,
        )