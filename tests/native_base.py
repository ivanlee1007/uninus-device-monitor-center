"""Bare-Core harness: real ConfigEntries manager + registries, no frontend.

Entries are inserted through the manager's item container directly because
``async_add`` would run the integration loader, which cannot see
custom_components under the temporary config dir; subentry mutations and
flow finishing use the real manager APIs. Never connects to a live host.
"""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import ConfigEntries, ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.uninus_device_monitor_center.const import (
    DOMAIN,
    SUBENTRY_TYPE_DEVICE,
)
from custom_components.uninus_device_monitor_center.records import validate_core_payload

REPO_ROOT = Path(__file__).resolve().parents[1]


class NativeCase(unittest.IsolatedAsyncioTestCase):
    """Real Core pieces in a temporary config dir; never a live install."""

    async def asyncSetUp(self) -> None:
        root = REPO_ROOT / ".test-tmp"
        root.mkdir(exist_ok=True)
        self._tmp = TemporaryDirectory(dir=str(root))
        self.hass = HomeAssistant(self._tmp.name)
        self.hass.config_entries = ConfigEntries(self.hass, {})
        await self.hass.config_entries.async_initialize()
        # Registry bootstrap differs across Core versions: 2026.12 requires an
        # explicit device-registry setup before async_get, while 2025.12's
        # module-level async_load asserts the registry is not loaded yet.
        # The order that works on both: setup (when the symbol exists) ->
        # module-level async_load -> async_get handles (singleton-cached).
        dr_setup = getattr(dr, "async_setup", None)
        if callable(dr_setup):
            dr_setup(self.hass)
        await dr.async_load(self.hass)
        await er.async_load(self.hass)
        self.dev_reg = dr.async_get(self.hass)
        self.ent_reg = er.async_get(self.hass)

    async def asyncTearDown(self) -> None:
        await self.hass.async_stop(force=True)
        await asyncio.to_thread(self._tmp.cleanup)

    # -- fixtures ---------------------------------------------------------

    def make_entry(self, title: str = "Farm Center", options: dict | None = None) -> ConfigEntry:
        entry = ConfigEntry(
            version=1,
            minor_version=1,
            domain=DOMAIN,
            title=title,
            data={"schema_version": 1},
            options=dict(options) if options is not None else {},
            source="user",
            unique_id=None,
            discovery_keys={},
            subentries_data=[],
        )
        self.hass.config_entries._entries[entry.entry_id] = entry
        return entry

    def make_device(self, entry: ConfigEntry, key: str):
        return self.dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("device_monitor_fixture", key)},
        )

    def make_entity(self, device, unique: str, domain: str = "sensor"):
        return self.ent_reg.async_get_or_create(
            domain, "monitor_fixture", unique, device_id=device.id
        )

    def payload(
        self,
        device_id: str,
        rep_entity: str,
        *,
        name: str | None = None,
        labels: list[dict[str, Any]] | None = None,
        rep_mode: str = "state",
        rep_attribute: str | None = None,
    ) -> dict[str, Any]:
        return validate_core_payload(
            {
                "name": name,
                "device_id": device_id,
                "rep_entity": rep_entity,
                "rep_mode": rep_mode,
                "rep_attribute": rep_attribute,
                "labels": list(labels or []),
            }
        )

    def add_subentry(
        self, entry: ConfigEntry, payload: dict[str, Any], title: str = "Sub"
    ) -> ConfigSubentry:
        subentry = ConfigSubentry(
            data=MappingProxyType(dict(payload)),
            subentry_type=SUBENTRY_TYPE_DEVICE,
            title=title,
            unique_id=uuid4().hex,
        )
        self.hass.config_entries.async_add_subentry(entry, subentry)
        return subentry

    def new_subentry_flow(
        self, entry: ConfigEntry, *, source: str = "user", subentry_id: str | None = None
    ):
        from custom_components.uninus_device_monitor_center.config_flow import (
            DeviceSubentryFlow,
        )

        flow = DeviceSubentryFlow()
        flow.hass = self.hass
        flow.handler = (entry.entry_id, SUBENTRY_TYPE_DEVICE)
        context: dict[str, Any] = {"source": source}
        if subentry_id is not None:
            context["entry_id"] = entry.entry_id
            context["subentry_id"] = subentry_id
        flow.context = context
        return flow