"""The UNiNUS Device Monitoring Center integration.

One config entry = one monitoring center; each monitored device is a
native config subentry with a stable ``subentry_id`` (docs/02 §10,
docs/03 §2). Subentry mutations fire the entry's update listeners; the
listener rebuilds the runtime projection in place — no entry reload is
needed for the entry-level summary sensor.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import (
    ALL_SERVICES,
    CARD_VERSION,
    DOMAIN,
)
from .runtime import CenterRuntime

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]
# Config-entry-only integration (hassfest CONFIG_SCHEMA check).
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_RESOURCE_PATH = f"/{DOMAIN}/uninus-device-monitor-center-card.js"
# Shared-resource lifecycle sentinels (hass.data keys), ported from the shipped
# nutrient-tank/water-control pattern: the lock serialises the startup task
# against entry-setup repairs; the flag stops a still-pending startup task from
# re-adding the resource after an uninstall removed it.
_RESOURCE_LOCK = f"{DOMAIN}.dashboard_resource_lock"
_RESOURCE_REMOVED = f"{DOMAIN}.dashboard_resource_removed"


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Serve the bundled card, register the snapshot feed, and converge the
    Lovelace card resource.

    Services are registered per entry setup (async_setup_entry) so the last
    entry's unload can remove them — zero-residue uninstall is asserted by
    the install-chain gate. The card resource converges through a bounded
    background task because Lovelace may set up after this component: a
    one-shot check raced it and silently skipped registration.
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
    _async_schedule_resource_registration(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a monitoring center from a config entry."""
    runtime = CenterRuntime(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    # Domain services ride the entry setup (has_service-guarded, so the
    # first entry registers and later ones no-op); async_unload_entry
    # removes exactly const.ALL_SERVICES when the last entry goes away.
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
    # Config-entry setup runs again on a warm reinstall; component setup does
    # not. Repair the resource collection before reporting the entry loaded.
    from homeassistant.components.lovelace.const import LOVELACE_DATA

    if hass.http is not None and hass.data.get(LOVELACE_DATA) is not None:
        await _async_ensure_card_resource(hass)
    return True


def _ours(hass: HomeAssistant, url: str) -> bool:
    """True only for resources pointing at this integration's own card module.

    A relative URL on our path is always ours. An absolute URL counts only on
    one of the host's own addresses (server_host / internal_url / external_url)
    — a foreign host serving the same path belongs to someone else and must
    never be touched or deduped against.
    """
    parts = urlsplit(url)
    if parts.path != CARD_RESOURCE_PATH:
        return False
    if not parts.netloc:
        return True
    own = [getattr(hass.config, "server_host", None)]
    for field in ("internal_url", "external_url"):
        value = getattr(hass.config, field, None)
        if value:
            own.append(urlsplit(value).netloc)
    own = [value for value in own if value]
    if not own:
        return False
    for value in own:
        if parts.netloc == value:
            return True
        own_host = urlsplit(f"http://{value}").hostname
        if parts.hostname and parts.hostname == own_host:
            return True
    return False


def _storage_resources(hass: HomeAssistant):
    """The Lovelace resource collection, but only in storage mode.

    YAML-mode Lovelace keeps resources in configuration.yaml — that collection
    is read-only and must never be written. ``resource_mode`` is the current
    attribute; ``mode`` is the older name (both probed, ported from shipped).
    Returns None when Lovelace is absent or not in storage mode.
    """
    from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_STORAGE

    lovelace = hass.data.get(LOVELACE_DATA)
    mode = getattr(lovelace, "resource_mode", None)
    if mode is None:
        mode = getattr(lovelace, "mode", None)
    return getattr(lovelace, "resources", None) if mode == MODE_STORAGE else None


def _card_resource_url() -> str:
    """Versioned module URL — the ``?v=`` query busts browser caches on upgrade."""
    return f"{CARD_RESOURCE_PATH}?v={CARD_VERSION}"


async def _async_converge_card_resource(hass: HomeAssistant) -> None:
    """Create or update the Lovelace card resource so the dashboard loads it.

    Converges to exactly one versioned resource: adopts (and dedupes) any
    existing copy of ours — unversioned, stale-version, or duplicated —
    updating it in place, and never touches foreign-host resources. Best
    effort: a failure logs the manual remedy and never breaks setup.
    """
    resources = _storage_resources(hass)
    if resources is None:
        _LOGGER.warning(
            "Card resource registration skipped (Lovelace storage mode "
            "unavailable). Add it manually under Settings > Dashboards > "
            "Resources: %s",
            CARD_RESOURCE_PATH,
        )
        return
    desired = _card_resource_url()
    try:
        await resources.async_get_info()
        items = [item for item in resources.async_items()]
        ours = [item for item in items if _ours(hass, item.get("url") or "")]
        keep = next((item for item in ours if item.get("url") == desired), None)
        if keep is None:
            keep = ours[0] if ours else None
        if keep is None:
            await resources.async_create_item({"res_type": "module", "url": desired})
            _LOGGER.info("Registered card resource %s", desired)
            return
        if keep.get("url") != desired or keep.get("type") != "module":
            await resources.async_update_item(
                keep["id"], {"res_type": "module", "url": desired}
            )
        for item in ours:
            if item["id"] != keep["id"]:
                await resources.async_delete_item(item["id"])
        _LOGGER.info("Converged card resource to %s", desired)
    except Exception:  # noqa: BLE001 - registration is best effort
        _LOGGER.exception(
            "Could not register the card resource; add it manually under "
            "Settings > Dashboards > Resources: %s",
            desired,
        )


async def _async_ensure_card_resource(hass: HomeAssistant) -> None:
    """Serialise the startup task and the config-entry repair of the resource."""
    async with hass.data.setdefault(_RESOURCE_LOCK, asyncio.Lock()):
        await _async_converge_card_resource(hass)


def _async_schedule_resource_registration(hass: HomeAssistant) -> None:
    """Converge the card resource once the Lovelace collection is ready.

    A one-shot check raced Lovelace's own setup: our entry can be set up
    first on a cold start, the resource would then never register, and nothing
    errored. Run a bounded background retry instead — poll for the dependency,
    break early when the core is already running without it (a minimal test
    core: it will never appear), then converge under the lock unless an
    uninstall removed the entry in the meantime.
    """
    from homeassistant.components.lovelace.const import LOVELACE_DATA

    async def _ensure_when_ready() -> None:
        for _ in range(10):
            lovelace = hass.data.get(LOVELACE_DATA)
            if lovelace is not None and getattr(lovelace, "resources", None) is not None:
                break
            if hass.state is CoreState.running:
                break
            await asyncio.sleep(0.5)
        async with hass.data.setdefault(_RESOURCE_LOCK, asyncio.Lock()):
            if not hass.data.get(_RESOURCE_REMOVED):
                await _async_converge_card_resource(hass)

    hass.async_create_task(_ensure_when_ready())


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
        # Service-level cleanup is this integration's responsibility: every
        # service in const.ALL_SERVICES is registered during entry setup, so
        # when the LAST entry goes away they must be removed too (zero-residue
        # uninstall — the install-chain gate asserts it by enumerating the
        # whole domain dict). A later entry setup re-registers them
        # (async_register_services guards with has_service).
        if not hass.data.get(DOMAIN):
            for service in ALL_SERVICES:
                if hass.services.has_service(DOMAIN, service):
                    hass.services.async_remove(DOMAIN, service)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the shared card resource once the last entry is uninstalled.

    Mirrors the service-residue gate: the resource is shared by every entry,
    so it only goes away with the last one. The removed flag stops a still-
    pending startup task from re-adding it moments later; a warm reinstall
    re-registers through the entry-setup repair.
    """
    async with hass.data.setdefault(_RESOURCE_LOCK, asyncio.Lock()):
        if any(
            other.entry_id != entry.entry_id
            for other in hass.config_entries.async_entries(DOMAIN)
        ):
            return
        hass.data[_RESOURCE_REMOVED] = True
        resources = _storage_resources(hass)
        if resources is None:
            return
        await resources.async_get_info()
        for item in list(resources.async_items()):
            if _ours(hass, item.get("url") or ""):
                await resources.async_delete_item(item["id"])