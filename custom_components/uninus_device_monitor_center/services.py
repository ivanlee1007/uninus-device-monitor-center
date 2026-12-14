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
from types import MappingProxyType
from typing import Any
from uuid import uuid4

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .alert_rules import validate_alert_rules
from .audit_store import render_csv, sha256_text
from .const import (
    CONF_ALERT_RULES,
    CONF_DEVICE_ID,
    CONF_DISPLAY_ORDER,
    CONF_GROUP_ID,
    CONF_GROUPS,
    CONF_LABELS,
    CONF_NAME,
    CONF_REP_ATTRIBUTE,
    CONF_REP_ENTITY,
    CONF_REP_MODE,
    CONF_SERVICE_DAYS,
    CONF_SERVICE_ENTRY_ID,
    CONF_SERVICE_GROUPS,
    CONF_SERVICE_RULE_ID,
    CONF_SERVICE_RULES,
    CONF_SERVICE_SEVERITY,
    CONF_SERVICE_SUBENTRY_ID,
    CONF_SERVICE_SUBENTRY_IDS,
    CONF_SEVERITY_RULES,
    DEFAULT_DEVICE_TITLE_FALLBACK,
    DISPLAY_MODES,
    DOMAIN,
    LABEL_ENTITY_KEY,
    MAX_AUDIT_RETENTION_DAYS,
    SERVICE_ADD_DEVICE,
    SERVICE_EXPORT_AUDIT,
    SERVICE_REMOVE_DEVICE,
    SERVICE_SAVE_ALERT_RULES,
    SERVICE_SAVE_GROUPS,
    SERVICE_SAVE_SEVERITY_RULES,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
    SERVICE_UPDATE_DEVICE,
    SEVERITY_LEVELS,
    SUBENTRY_TYPE_DEVICE,
)
from .groups import validate_groups
from .records import RecordError, validate_core_payload
from .severity_rules import validate_severity_rules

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

# -- M8: in-card settings management (docs/02 §9 front-end surface) ----------

ADD_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_DEVICE_ID): cv.string,
        vol.Required(CONF_REP_ENTITY): cv.string,
        vol.Required(CONF_REP_MODE): vol.In(DISPLAY_MODES),
        vol.Optional(CONF_REP_ATTRIBUTE): cv.string,
        vol.Optional(CONF_LABELS, default=[]): cv.ensure_list,
        vol.Optional(CONF_GROUP_ID): cv.string,
    }
)

UPDATE_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_SUBENTRY_ID): cv.string,
        vol.Optional(CONF_NAME): cv.string,
        vol.Optional(CONF_REP_ENTITY): cv.string,
        vol.Optional(CONF_REP_MODE): vol.In(DISPLAY_MODES),
        vol.Optional(CONF_REP_ATTRIBUTE): cv.string,
        vol.Optional(CONF_LABELS): cv.ensure_list,
        vol.Optional(CONF_GROUP_ID): cv.string,
    }
)

REMOVE_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_SUBENTRY_ID): cv.string,
    }
)

SAVE_RULES_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_RULES): cv.ensure_list,
    }
)

SAVE_GROUPS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SERVICE_ENTRY_ID): cv.string,
        vol.Required(CONF_SERVICE_GROUPS): dict,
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


def _resolve_entry(hass: HomeAssistant, entry_id: str, service: str) -> ConfigEntry:
    """Look up one monitoring center entry or raise a service error."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise HomeAssistantError(f"{service}: unknown monitoring center {entry_id}")
    return entry


def _resolve_device_subentry(
    entry: ConfigEntry, subentry_id: str, service: str
) -> ConfigSubentry:
    subentry = entry.subentries.get(subentry_id)
    if subentry is None or subentry.subentry_type != SUBENTRY_TYPE_DEVICE:
        raise HomeAssistantError(f"{service}: unknown device subentry {subentry_id}")
    return subentry


def _resolve_device_title(hass: HomeAssistant, core: dict[str, Any]) -> str:
    """Mirror DeviceSubentryFlow._resolve_title: name → device name → fallback."""
    name = core.get(CONF_NAME)
    if name:
        return str(name)
    device_id = core.get(CONF_DEVICE_ID)
    device = dr.async_get(hass).async_get(device_id) if device_id else None
    if device is not None:
        return device.name_by_user or device.name or DEFAULT_DEVICE_TITLE_FALLBACK
    return DEFAULT_DEVICE_TITLE_FALLBACK


def _check_device_payload(
    hass: HomeAssistant,
    entry: ConfigEntry,
    core: dict[str, Any],
    service: str,
    *,
    skip_subentry_id: str | None = None,
) -> None:
    """Registry-level parity with the subentry flow (M8).

    The flow rejects unknown devices, already-monitored device ids, and
    entities that do not exist or do not belong to the device; the services
    enforce the same invariants so the card surface cannot weaken them.
    """
    device_id = core[CONF_DEVICE_ID]
    if dr.async_get(hass).async_get(device_id) is None:
        raise HomeAssistantError(f"{service}: device_not_found")
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TYPE_DEVICE:
            continue
        if subentry.subentry_id == skip_subentry_id:
            continue
        if subentry.data.get(CONF_DEVICE_ID) == device_id:
            raise HomeAssistantError(f"{service}: device_already_monitored")
    entities = er.async_get(hass)
    representative = entities.async_get(core[CONF_REP_ENTITY])
    if representative is None:
        raise HomeAssistantError(f"{service}: entity_not_found")
    if representative.device_id != device_id:
        raise HomeAssistantError(f"{service}: entity_not_in_device")
    for label in core.get(CONF_LABELS) or []:
        entity = entities.async_get(label[LABEL_ENTITY_KEY])
        if entity is None:
            raise HomeAssistantError(f"{service}: label_entity_not_found")
        if entity.device_id != device_id:
            raise HomeAssistantError(f"{service}: label_entity_not_in_device")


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

    # -- M8: in-card settings management services --------------------------

    if not hass.services.has_service(DOMAIN, SERVICE_ADD_DEVICE):

        async def handle_add_device(call: ServiceCall) -> dict[str, Any]:
            """Create one device subentry; returns its stable subentry id."""
            service = "add_device"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            raw = {
                key: value
                for key, value in call.data.items()
                if key != CONF_SERVICE_ENTRY_ID
            }
            try:
                core = validate_core_payload(raw)
            except RecordError as err:
                raise HomeAssistantError(
                    f"{service}: {err.field}: {err.reason}"
                ) from err
            _check_device_payload(hass, entry, core, service)
            subentry = ConfigSubentry(
                data=MappingProxyType(dict(core)),
                subentry_type=SUBENTRY_TYPE_DEVICE,
                title=_resolve_device_title(hass, core),
                unique_id=uuid4().hex,
            )
            hass.config_entries.async_add_subentry(entry, subentry)
            return {"subentry_id": subentry.subentry_id}

        hass.services.async_register(
            DOMAIN,
            SERVICE_ADD_DEVICE,
            handle_add_device,
            schema=ADD_DEVICE_SCHEMA,
            supports_response=True,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_UPDATE_DEVICE):

        async def handle_update_device(call: ServiceCall) -> None:
            """Edit one device subentry in place; device_id is immutable.

            An empty group_id unassigns the member; omitted keys keep their
            stored value. Audit rows keep referencing the old state by design
            (append-only history).
            """
            service = "update_device"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            subentry = _resolve_device_subentry(
                entry, call.data[CONF_SERVICE_SUBENTRY_ID], service
            )
            merged: dict[str, Any] = dict(subentry.data)
            for key in (
                CONF_NAME,
                CONF_REP_ENTITY,
                CONF_REP_MODE,
                CONF_REP_ATTRIBUTE,
                CONF_LABELS,
                CONF_GROUP_ID,
            ):
                if key not in call.data:
                    continue
                value = call.data[key]
                if key == CONF_GROUP_ID and not value:
                    merged.pop(CONF_GROUP_ID, None)
                else:
                    merged[key] = value
            try:
                core = validate_core_payload(merged)
            except RecordError as err:
                raise HomeAssistantError(
                    f"{service}: {err.field}: {err.reason}"
                ) from err
            _check_device_payload(
                hass, entry, core, service, skip_subentry_id=subentry.subentry_id
            )
            hass.config_entries.async_update_subentry(
                entry,
                subentry,
                data=dict(core),
                title=_resolve_device_title(hass, core),
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_UPDATE_DEVICE,
            handle_update_device,
            schema=UPDATE_DEVICE_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_REMOVE_DEVICE):

        async def handle_remove_device(call: ServiceCall) -> None:
            """Delete one device subentry (history keeps the old id)."""
            service = "remove_device"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            _resolve_device_subentry(
                entry, call.data[CONF_SERVICE_SUBENTRY_ID], service
            )
            hass.config_entries.async_remove_subentry(
                entry, call.data[CONF_SERVICE_SUBENTRY_ID]
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_REMOVE_DEVICE,
            handle_remove_device,
            schema=REMOVE_DEVICE_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SAVE_SEVERITY_RULES):

        async def handle_save_severity_rules(call: ServiceCall) -> None:
            """Replace the ordered severity rule list (backend-validated)."""
            service = "save_severity_rules"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            try:
                rules = validate_severity_rules(list(call.data[CONF_SERVICE_RULES]))
            except RecordError as err:
                raise HomeAssistantError(
                    f"{service}: {err.field}: {err.reason}"
                ) from err
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_SEVERITY_RULES: rules}
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_SAVE_SEVERITY_RULES,
            handle_save_severity_rules,
            schema=SAVE_RULES_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SAVE_ALERT_RULES):

        async def handle_save_alert_rules(call: ServiceCall) -> None:
            """Replace the alert rule list (backend-validated, docs/03 §3.2)."""
            service = "save_alert_rules"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            try:
                rules = validate_alert_rules(list(call.data[CONF_SERVICE_RULES]))
            except RecordError as err:
                raise HomeAssistantError(
                    f"{service}: {err.field}: {err.reason}"
                ) from err
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_ALERT_RULES: rules}
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_SAVE_ALERT_RULES,
            handle_save_alert_rules,
            schema=SAVE_RULES_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SAVE_GROUPS):

        async def handle_save_groups(call: ServiceCall) -> None:
            """Replace the group definitions; membership lives on subentries."""
            service = "save_groups"
            entry = _resolve_entry(hass, call.data[CONF_SERVICE_ENTRY_ID], service)
            try:
                groups = validate_groups(call.data[CONF_SERVICE_GROUPS])
            except RecordError as err:
                raise HomeAssistantError(
                    f"{service}: {err.field}: {err.reason}"
                ) from err
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_GROUPS: groups}
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_SAVE_GROUPS,
            handle_save_groups,
            schema=SAVE_GROUPS_SCHEMA,
        )