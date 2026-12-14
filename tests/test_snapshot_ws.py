"""Snapshot WebSocket feed against the real Core command dispatcher.

Uses the proven ActiveConnection pattern (direct dispatch, JSON output) and
per-entity permission stubs: a restricted user must never receive values,
timestamps, or availability for entities it may not read (docs/03 §3.4).
"""

from __future__ import annotations

import json
import logging
import unittest

from homeassistant.components.websocket_api.connection import ActiveConnection
from native_base import NativeCase

from custom_components.uninus_device_monitor_center.const import (
    DOMAIN,
    WS_TYPE_SNAPSHOT,
)
from custom_components.uninus_device_monitor_center.runtime import CenterRuntime
from custom_components.uninus_device_monitor_center.snapshot_ws import (
    async_register_snapshot_websocket,
)


class StubPermissions:
    def __init__(self, allowed):
        self._allowed = allowed

    def check_entity(self, entity_id, policy):  # noqa: ARG002 - policy unused
        return True if self._allowed is None else entity_id in self._allowed


class StubUser:
    def __init__(self, allowed=None):
        self.is_admin = allowed is None
        self.permissions = StubPermissions(allowed)
        self.name = "stub-user"
        self.id = "stub-user-id"


class StubRefreshToken:
    id = "test-refresh-token"


class SnapshotWsTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        async_register_snapshot_websocket(self.hass)
        self.entry = self.make_entry("中心 A")
        self.dev_a = self.make_device(self.entry, "dev-a")
        self.ent_a1 = self.make_entity(self.dev_a, "a1")
        self.ent_a2 = self.make_entity(self.dev_a, "a2")
        self.add_subentry(
            self.entry,
            self.payload(
                self.dev_a.id,
                self.ent_a1.entity_id,
                labels=[{"entity_id": self.ent_a2.entity_id, "mode": "state", "attribute": None}],
            ),
        )
        self.hass.states.async_set(self.ent_a1.entity_id, "on", {"battery": 5})
        self.hass.states.async_set(self.ent_a2.entity_id, "unavailable")
        runtime = CenterRuntime(self.hass, self.entry)
        self.hass.data.setdefault(DOMAIN, {})[self.entry.entry_id] = runtime

    def connect(self, user):
        output: list = []
        args = [
            logging.getLogger(__name__),
            self.hass,
            output.append,
            user,
            StubRefreshToken(),
        ]
        # Cross-version signature: 2026.12 adds a required `remote` positional
        # parameter (refresh_token became optional); 2025.12 takes the five
        # arguments above. Count required positional arguments from the code
        # object — inspect.signature() would evaluate PEP 749 lazy annotations
        # on Python 3.14+ and trip HA's TYPE_CHECKING-only WebSocketAdapter.
        init = ActiveConnection.__init__
        required_positional = init.__code__.co_argcount - len(init.__defaults__ or ())
        if required_positional >= 7:  # self + 6 required (2026.12 layout)
            args.append("127.0.0.1")
        connection = ActiveConnection(*args)
        return connection, output

    async def request(self, connection, output, msg):
        before = len(output)
        connection.async_handle(msg)
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(before + 1, len(output))
        response = output[-1]
        return json.loads(response) if isinstance(response, (bytes, str)) else response

    async def test_full_projection_for_admin(self):
        connection, output = self.connect(StubUser())
        response = await self.request(
            connection, output, {"id": 1, "type": WS_TYPE_SNAPSHOT}
        )
        self.assertTrue(response["success"], response)
        result = response["result"]
        self.assertEqual(1, result["schema_version"])
        self.assertEqual(1, len(result["centers"]))
        center = result["centers"][0]
        self.assertEqual(self.entry.entry_id, center["entry_id"])
        device = center["devices"][0]
        self.assertEqual("on", device["rep"]["value"])
        self.assertTrue(device["rep"]["available"])
        self.assertIsNotNone(device["rep"]["last_changed"])
        self.assertFalse(device["labels"][0]["available"])  # unavailable state
        # M3: severity rides along — no rules configured, so the readable
        # rep is normal and the unavailable label/device aggregate to offline.
        self.assertEqual("normal", device["rep"]["severity"]["level"])
        self.assertEqual("no_rule", device["rep"]["severity"]["reason"])
        self.assertEqual("offline", device["labels"][0]["severity"]["level"])
        self.assertEqual("offline", device["severity"]["level"])
        self.assertEqual(
            {"devices": 1, "labels": 1, "entities": 2, "invalid": 0,
             "severity": {"normal": 0, "info": 0, "warning": 0, "critical": 0, "offline": 1},
             "alerts": 0},
            center["counts"],
        )
        self.assertEqual(center["counts"], result["totals"])

    async def test_restricted_user_never_sees_unreadable_slots(self):
        connection, output = self.connect(StubUser(allowed={self.ent_a1.entity_id}))
        response = await self.request(
            connection, output, {"id": 2, "type": WS_TYPE_SNAPSHOT}
        )
        result = response["result"]
        device = result["centers"][0]["devices"][0]
        self.assertEqual("on", device["rep"]["value"])
        self.assertEqual([], device["labels"])  # sensor.a2 filtered out entirely
        self.assertEqual(1, result["centers"][0]["counts"]["entities"])

    async def test_no_user_never_reads_anything(self):
        connection, output = self.connect(None)
        response = await self.request(
            connection, output, {"id": 3, "type": WS_TYPE_SNAPSHOT}
        )
        result = response["result"]
        device = result["centers"][0]["devices"][0]
        self.assertIsNone(device["rep"])
        self.assertEqual([], device["labels"])

    async def test_entry_and_device_filters_narrow(self):
        second = self.make_entry("中心 B")
        dev_b = self.make_device(second, "dev-b")
        ent_b1 = self.make_entity(dev_b, "b1")
        self.add_subentry(second, self.payload(dev_b.id, ent_b1.entity_id))
        self.hass.data[DOMAIN][second.entry_id] = CenterRuntime(self.hass, second)
        self.hass.states.async_set(ent_b1.entity_id, "off")

        connection, output = self.connect(StubUser())
        response = await self.request(
            connection, output, {"id": 4, "type": WS_TYPE_SNAPSHOT, "entry_id": second.entry_id}
        )
        result = response["result"]
        self.assertEqual([second.entry_id], [c["entry_id"] for c in result["centers"]])

        response = await self.request(
            connection,
            output,
            {"id": 5, "type": WS_TYPE_SNAPSHOT, "device_ids": [dev_b.id]},
        )
        result = response["result"]
        self.assertEqual(
            {second.entry_id}, {c["entry_id"] for c in result["centers"] if c["devices"]}
        )
        self.assertEqual(1, result["totals"]["devices"])

    async def test_rules_from_options_reach_the_feed(self):
        entry = self.make_entry(
            "Rule Center",
            options={
                "severity_rules": [
                    {
                        "condition": {"type": "domain", "value": "sensor"},
                        "severity": "warning",
                        "color": "#ef6c00",
                    }
                ]
            },
        )
        dev = self.make_device(entry, "dev-r")
        ent = self.make_entity(dev, "r1")
        self.add_subentry(entry, self.payload(dev.id, ent.entity_id))
        self.hass.states.async_set(ent.entity_id, "on")
        self.hass.data[DOMAIN][entry.entry_id] = CenterRuntime(self.hass, entry)
        connection, output = self.connect(StubUser())
        response = await self.request(
            connection,
            output,
            {"id": 7, "type": WS_TYPE_SNAPSHOT, "entry_id": entry.entry_id},
        )
        self.assertTrue(response["success"], response)
        device = response["result"]["centers"][0]["devices"][0]
        severity = device["rep"]["severity"]
        self.assertEqual("warning", severity["level"])
        self.assertEqual("#ef6c00", severity["color"])
        self.assertEqual("rule_matched#0", severity["reason"])
        self.assertEqual("warning", device["severity"]["level"])

    async def test_invalid_schema_is_rejected(self):
        connection, output = self.connect(StubUser())
        response = await self.request(
            connection,
            output,
            {"id": 6, "type": WS_TYPE_SNAPSHOT, "device_ids": "not-a-list"},
        )
        self.assertFalse(response["success"], response)


if __name__ == "__main__":
    unittest.main()