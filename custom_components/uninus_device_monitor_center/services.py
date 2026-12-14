"""Integration services (docs/02 §8): arrange-mode order persistence.

The card never writes backend state directly; it calls
``uninus_device_monitor_center.set_display_order`` and the entry options
carry the result. Writing goes through ``async_update_entry`` so the entry's
update listeners fire and the runtime/snapshot pick the new order up
without a reload (card re-render shows it immediately).
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_DISPLAY_ORDER,
    CONF_SERVICE_ENTRY_ID,
    CONF_SERVICE_RULE_ID,
    CONF_SERVICE_SUBENTRY_IDS,
    DOMAIN,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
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