"""Runtime projection, update-listener reconcile, and summary sensor.

The listener path runs through the real ConfigEntries manager: subentry
mutations fire the entry's update listeners exactly like production
(docs/03 §3: in-place rebuild, no reload for the entry-level sensor).
"""

from __future__ import annotations

import unittest
from types import MappingProxyType
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import Platform
from native_base import NativeCase

from custom_components.uninus_device_monitor_center import (
    async_setup_entry,
    async_unload_entry,
)
from custom_components.uninus_device_monitor_center.const import (
    DOMAIN,
    SCHEMA_VERSION,
    SUBENTRY_TYPE_DEVICE,
)
from custom_components.uninus_device_monitor_center.runtime import CenterRuntime
from custom_components.uninus_device_monitor_center.sensor import CenterSummarySensor


class RuntimeSensorTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.entry = self.make_entry()
        self.dev_a = self.make_device(self.entry, "dev-a")
        self.dev_b = self.make_device(self.entry, "dev-b")
        self.ent_a1 = self.make_entity(self.dev_a, "a1")
        self.ent_a2 = self.make_entity(self.dev_a, "a2")
        self.ent_b1 = self.make_entity(self.dev_b, "b1")

    async def setup_center(self):
        with patch.object(
            self.hass.config_entries, "async_forward_entry_setups", AsyncMock()
        ) as forward, patch.object(
            self.hass.config_entries, "async_unload_platforms", AsyncMock(return_value=True)
        ):
            self.assertTrue(await async_setup_entry(self.hass, self.entry))
            forward.assert_awaited_once_with(self.entry, [Platform.SENSOR])
        return self.hass.data[DOMAIN][self.entry.entry_id]

    # -- lifecycle + listener ----------------------------------------------

    async def test_setup_counts_and_listener_reconcile(self):
        self.add_subentry(self.entry, self.payload(self.dev_a.id, self.ent_a1.entity_id))
        self.add_subentry(self.entry, self.payload(self.dev_b.id, self.ent_b1.entity_id))
        runtime = await self.setup_center()
        self.assertEqual(2, runtime.devices_count)

        sub3 = self.add_subentry(
            self.entry,
            self.payload(
                self.dev_a.id,
                self.ent_a2.entity_id,
                labels=[{"entity_id": self.ent_b1.entity_id, "mode": "state", "attribute": None}],
            ),
        )
        await self.hass.async_block_till_done()
        self.assertEqual(3, runtime.devices_count)

        self.hass.config_entries.async_remove_subentry(self.entry, sub3.subentry_id)
        await self.hass.async_block_till_done()
        self.assertEqual(2, runtime.devices_count)

    async def test_invalid_subentry_is_quarantined(self):
        bad = ConfigSubentry(
            data=MappingProxyType(
                {"device_id": self.dev_a.id, "rep_entity": "sensor.x", "rep_mode": "weird"}
            ),
            subentry_type=SUBENTRY_TYPE_DEVICE,
            title="Bad",
            unique_id=uuid4().hex,
        )
        self.hass.config_entries.async_add_subentry(self.entry, bad)
        good = self.add_subentry(
            self.entry, self.payload(self.dev_a.id, self.ent_a1.entity_id)
        )
        runtime = await self.setup_center()
        self.assertEqual(1, runtime.devices_count)
        self.assertEqual(1, len(runtime.invalid_records))
        self.assertEqual(bad.subentry_id, runtime.invalid_records[0]["subentry_id"])
        self.assertEqual("invalid_mode", runtime.invalid_records[0]["reason"])
        self.assertIn(good.subentry_id, runtime.devices)

    async def test_unload_clears_runtime(self):
        await self.setup_center()
        with patch.object(
            self.hass.config_entries, "async_unload_platforms", AsyncMock(return_value=True)
        ):
            self.assertTrue(await async_unload_entry(self.hass, self.entry))
        self.assertNotIn(self.entry.entry_id, self.hass.data.get(DOMAIN, {}))

    async def test_services_removed_only_with_last_entry(self):
        """Zero-residue uninstall: the gate's last assertion, in-process.

        Enumerates the WHOLE domain service dict, never a name list: a
        service registered by a later feature but missed in
        const.ALL_SERVICES (the unload list) must fail here exactly like
        the live gate's residue check — a named-list assertion is how the
        six M8 services once leaked past CI to a release.
        """
        from custom_components.uninus_device_monitor_center.const import ALL_SERVICES

        def domain_services() -> set[str]:
            return set(self.hass.services.async_services().get(DOMAIN, {}))

        entry2 = self.make_entry("Second Center")
        await self.setup_center()
        with patch.object(
            self.hass.config_entries, "async_forward_entry_setups", AsyncMock()
        ), patch.object(
            self.hass.config_entries,
            "async_unload_platforms",
            AsyncMock(return_value=True),
        ):
            self.assertTrue(await async_setup_entry(self.hass, entry2))
        # Registration contract: exactly const.ALL_SERVICES is live — a
        # future service missing from the contract fails right here.
        self.assertEqual(set(ALL_SERVICES), domain_services())
        with patch.object(
            self.hass.config_entries,
            "async_unload_platforms",
            AsyncMock(return_value=True),
        ):
            self.assertTrue(await async_unload_entry(self.hass, self.entry))
        # One entry remains — the shared services stay registered.
        self.assertEqual(set(ALL_SERVICES), domain_services())
        # (and the whole-dict check above also proves nothing extra leaked)
        with patch.object(
            self.hass.config_entries,
            "async_unload_platforms",
            AsyncMock(return_value=True),
        ):
            self.assertTrue(await async_unload_entry(self.hass, entry2))
        # Last entry gone — zero service residue (whole-dict enumeration).
        self.assertEqual(set(), domain_services())

    # -- sensor projection ---------------------------------------------------

    async def test_sensor_projection_and_subscribe(self):
        self.add_subentry(
            self.entry,
            self.payload(
                self.dev_a.id,
                self.ent_a1.entity_id,
                labels=[{"entity_id": self.ent_a2.entity_id, "mode": "state", "attribute": None}],
            ),
        )
        self.add_subentry(self.entry, self.payload(self.dev_b.id, self.ent_b1.entity_id))
        runtime = CenterRuntime(self.hass, self.entry)
        sensor = CenterSummarySensor(self.entry, runtime)

        self.assertEqual(2, sensor.native_value)
        self.assertEqual(f"{self.entry.entry_id}_summary", sensor.unique_id)
        self.assertEqual(
            {(DOMAIN, self.entry.entry_id)}, sensor.device_info["identifiers"]
        )
        attrs = sensor.extra_state_attributes
        self.assertEqual(SCHEMA_VERSION, attrs["schema_version"])
        self.assertEqual(2, attrs["devices_total"])
        self.assertEqual(0, attrs["devices_invalid_total"])
        self.assertEqual({}, attrs["invalid_reasons"])
        self.assertEqual(1, attrs["labels_total"])
        # rep a1 + label a2 + rep b1 = 3 unique entities
        self.assertEqual(3, attrs["monitored_entities_total"])

        calls: list[int] = []
        unsubscribe = runtime.subscribe(lambda: calls.append(1))
        runtime.rebuild()
        self.assertEqual(1, len(calls))
        unsubscribe()
        runtime.rebuild()
        self.assertEqual(1, len(calls))

    async def test_sensor_reflects_quarantine(self):
        bad = ConfigSubentry(
            data=MappingProxyType({"device_id": self.dev_a.id, "rep_entity": ""}),
            subentry_type=SUBENTRY_TYPE_DEVICE,
            title="Bad",
            unique_id=uuid4().hex,
        )
        self.hass.config_entries.async_add_subentry(self.entry, bad)
        runtime = CenterRuntime(self.hass, self.entry)
        sensor = CenterSummarySensor(self.entry, runtime)
        self.assertEqual(0, sensor.native_value)
        attrs = sensor.extra_state_attributes
        self.assertEqual(1, attrs["devices_invalid_total"])
        self.assertEqual(
            {bad.subentry_id: "invalid_entity_id"}, attrs["invalid_reasons"]
        )


if __name__ == "__main__":
    unittest.main()