"""The UNiNUS Device Monitoring Center integration.

One config entry = one monitoring center; each monitored device is a
native config subentry with a stable ``subentry_id`` (docs/02 §10,
docs/03 §2). Subentry mutations fire the entry's update listeners; the
listener rebuilds the runtime projection in place — no entry reload is
needed for the entry-level summary sensor.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import (
    DOMAIN,
    SERVICE_EXPORT_AUDIT,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
)
from .runtime import CenterRuntime

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]
# Config-entry-only integration (hassfest CONFIG_SCHEMA check).
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_RESOURCE_PATH = f"/{DOMAIN}/uninus-device-monitor-center-card.js"


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Serve the bundled card and register the snapshot feed.

    Services are registered per entry setup (async_setup_entry) so the last
    entry's unload can remove them — zero-residue uninstall is asserted by
    the install-chain gate.
    """
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                f"/{DOMAIN}",
                str(Path(__file__).parent / "www"),
                cache_headers=False,
            )
        ]
    )
    from .snapshot_ws import async_register_snapshot_websocket

    async_register_snapshot_websocket(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a monitoring center from a config entry."""
    runtime = CenterRuntime(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    # M4/M5/M6 services ride the entry setup (has_service-guarded, so the
    # first entry registers and later ones no-op); async_unload_entry
    # removes them when the last entry goes away.
    from .services import async_register_services

    async_register_services(hass)
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    # M6: load the audit ledger before the engine starts (retention cleanup
    # included); corrupt lines are skipped-and-counted, never fatal.
    await hass.async_add_executor_job(runtime.audit_load)
    # M5: backend alert engine — dual-track listener (state events + 5s tick),
    # 24/7 independent of the card; entry unload detaches via async_on_unload.
    from .alert_dispatch import CenterAlertEngine

    runtime.alert_engine = CenterAlertEngine(hass, runtime)
    runtime.alert_engine.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await _ensure_lovelace_card_resource(hass)
    return True


async def _ensure_lovelace_card_resource(hass: HomeAssistant) -> None:
    """Register the card's Lovelace resource once (idempotent, best-effort).

    Marketplace and HACS installs do not register card resources, so without
    this the installed card stays invisible to dashboards. Matching is by
    path ignoring any ``?v=`` query, so version bumps and re-registrations
    never create duplicates. Failures never break entry setup.
    """
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
    except Exception:  # noqa: BLE001 - mock/stub environments without lovelace
        return

    data = hass.data.get(LOVELACE_DATA)
    collection = getattr(data, "resources", None)
    if collection is None:
        return
    try:
        items = collection.async_items()
    except Exception:  # noqa: BLE001 - best-effort registration
        return
    for item in items:
        url = item.get("url", "") if isinstance(item, dict) else ""
        if url.split("?", 1)[0] == CARD_RESOURCE_PATH:
            return
    try:
        await collection.async_create_item({"url": CARD_RESOURCE_PATH, "res_type": "module"})
    except Exception as err:  # noqa: BLE001 - best-effort registration
        _LOGGER.warning("could not register Lovelace card resource: %s", err)


async def _async_entry_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Rebuild the runtime projection when the entry (or subentries) change."""
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if runtime is not None:
        runtime.rebuild()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a monitoring center config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        # Service-level cleanup is this integration's responsibility: the
        # three services are registered during entry setup, so when the
        # LAST entry goes away they must be removed too (zero-residue
        # uninstall — the install-chain gate asserts it). A later entry
        # setup re-registers them (async_register_services guards with
        # has_service).
        if not hass.data.get(DOMAIN):
            for service in (
                SERVICE_SET_DISPLAY_ORDER,
                SERVICE_TEST_ALERT_RULE,
                SERVICE_EXPORT_AUDIT,
            ):
                if hass.services.has_service(DOMAIN, service):
                    hass.services.async_remove(DOMAIN, service)
    return unload_ok