"""Backend alert engine against the real ServiceRegistry (docs/03 §3.2).

The native harness runs bare (no real integrations loaded), so registering
fake services here is safe — the lineage repo's hijack lesson applies to
systems where real integrations own the same domains.

Covers: level-match firing (exact bound level), dual-track evaluation (tick
+ state events), cooldown bound to rule+target identity (content change
starts fresh silence), disabled rules, unregistered-service skip, target
expansion (entity/device → entities), payload merge, and test_rule.
"""

from __future__ import annotations

import asyncio
import unittest
from datetime import UTC, datetime

from homeassistant.exceptions import HomeAssistantError
from native_base import NativeCase

from custom_components.uninus_device_monitor_center.alert_dispatch import CenterAlertEngine
from custom_components.uninus_device_monitor_center.const import (
    CONF_ALERT_RULES,
    CONF_AUDIT_RETENTION_DAYS,
    CONF_GROUPS,
)
from custom_components.uninus_device_monitor_center.runtime import CenterRuntime


def rule(**overrides):
    base = {
        "id": "rule-1",
        "severity": "offline",
        "service": "demo_alert.fire",
        "target": {},
        "data": {},
        "cooldown_seconds": 0,
        "enabled": True,
    }
    base.update(overrides)
    return base


class AlertEngineTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.calls: list[dict] = []

        async def handler(call):
            self.calls.append(dict(call.data))

        self.hass.services.async_register("demo_alert", "fire", handler)
        self.entry = self.make_entry()
        self.dev = self.make_device(self.entry, "dev-alert")
        self.ent = self.make_entity(self.dev, "e1")
        self.subentry = self.add_subentry(
            self.entry, self.payload(self.dev.id, self.ent.entity_id)
        )
        self.runtime = CenterRuntime(self.hass, self.entry)
        self.engine = CenterAlertEngine(self.hass, self.runtime)

    def _rules(self, rules):
        self.runtime.alert_rules = rules

    async def test_missing_state_offline_matches_and_fires(self):
        # no state set → rep missing → offline → the offline rule fires
        self._rules([rule()])
        await self.engine._evaluate_all()
        self.assertEqual(1, len(self.calls))
        self.assertEqual({}, self.calls[0])  # empty target+data → empty payload

    async def test_level_mismatch_does_not_fire(self):
        self.hass.states.async_set(self.ent.entity_id, "on")
        self._rules([rule(severity="offline")])  # device is normal, rule wants offline
        await self.engine._evaluate_all()
        self.assertEqual([], self.calls)

    async def test_cooldown_blocks_repeat_but_content_change_restarts(self):
        self._rules([rule(cooldown_seconds=60)])
        await self.engine._evaluate_all()
        await self.engine._evaluate_all()
        self.assertEqual(1, len(self.calls))
        # changed content → new cooldown identity → fires again
        self._rules([rule(cooldown_seconds=60, severity="offline", service="demo_alert.fire",
                          data={"note": "changed"})])
        await self.engine._evaluate_all()
        self.assertEqual(2, len(self.calls))
        self.assertEqual({"note": "changed"}, self.calls[1])

    async def test_target_change_restarts_cooldown(self):
        self._rules([rule(cooldown_seconds=60)])
        await self.engine._evaluate_all()
        self._rules([rule(cooldown_seconds=60, target={"entity_id": [self.ent.entity_id]})])
        await self.engine._evaluate_all()
        self.assertEqual(2, len(self.calls))
        self.assertEqual([self.ent.entity_id], self.calls[1]["entity_id"])

    async def test_disabled_rule_never_fires(self):
        self._rules([rule(enabled=False)])
        await self.engine._evaluate_all()
        self.assertEqual([], self.calls)

    async def test_unregistered_service_is_skipped_not_crashed(self):
        self._rules([rule(service="demo_alert.gone")])
        await self.engine._evaluate_all()  # must not raise
        self.assertEqual([], self.calls)

    async def test_device_target_expands_to_entities_and_payload_merges(self):
        self._rules([rule(data={"message": "down"}, target={"device_id": [self.dev.id]})])
        await self.engine._evaluate_all()
        self.assertEqual(1, len(self.calls))
        self.assertEqual("down", self.calls[0]["message"])
        self.assertEqual([self.ent.entity_id], self.calls[0]["entity_id"])

    async def test_state_event_track_fires_for_monitored_entities_only(self):
        self.hass.states.async_set(self.ent.entity_id, "on")
        self._rules([rule(severity="normal")])
        # monitored entity change → evaluation → normal matches → fires
        self.engine._on_state_change(
            type("Event", (), {"data": {"entity_id": self.ent.entity_id}})()
        )
        await asyncio.sleep(0.05)
        self.assertEqual(1, len(self.calls))
        # unmonitored entity change → no evaluation
        self.engine._on_state_change(
            type("Event", (), {"data": {"entity_id": "sensor.not_monitored"}})()
        )
        await asyncio.sleep(0.05)
        self.assertEqual(1, len(self.calls))

    async def test_tick_track_fires(self):
        self._rules([rule()])
        await self.engine._on_tick(None)
        self.assertEqual(1, len(self.calls))

    async def test_test_rule_bypasses_cooldown_and_raises_on_unknown(self):
        self._rules([rule(cooldown_seconds=600)])
        self.assertTrue(await self.engine.test_rule("rule-1"))
        self.assertTrue(await self.engine.test_rule("rule-1"))  # bypass → fires again
        self.assertEqual(2, len(self.calls))
        with self.assertRaises(HomeAssistantError):
            await self.engine.test_rule("nope")

    async def test_test_rule_unregistered_service_raises(self):
        self._rules([rule(service="demo_alert.gone")])
        with self.assertRaises(HomeAssistantError):
            await self.engine.test_rule("rule-1")

    async def test_runtime_loads_and_validates_options_rules(self):
        entry = self.make_entry(
            "Opts", options={CONF_ALERT_RULES: [rule(), {"id": "bad"}]}
        )
        runtime = CenterRuntime(self.hass, entry)
        self.assertEqual([], runtime.alert_rules)  # corrupt list degrades to none
        entry2 = self.make_entry(
            "Opts2", options={CONF_ALERT_RULES: [rule()]}
        )
        runtime2 = CenterRuntime(self.hass, entry2)
        self.assertEqual(1, len(runtime2.alert_rules))
        self.assertEqual("rule-1", runtime2.alert_rules[0]["id"])

    # -- M6: audit ledger integration -----------------------------------------

    async def test_audit_seeds_silently_then_records_changes(self):
        await self.engine._evaluate_all(source="tick")
        self.assertEqual(0, len(self.runtime.audit_ring))  # first obs is silent
        self.hass.states.async_set(self.ent.entity_id, "on")
        await self.engine._evaluate_all(source="state_event")
        rows = self.runtime.audit_ring.records
        self.assertEqual(1, len(rows))
        self.assertEqual(self.ent.entity_id, rows[0]["entity_id"])
        self.assertEqual("", rows[0]["old_value"])
        self.assertEqual("on", rows[0]["new_value"])
        self.assertEqual("state_event", rows[0]["source"])
        self.assertEqual(self.subentry.subentry_id, rows[0]["device_id"])

    async def test_audit_diff_annotates_fired_action_and_level(self):
        await self.engine._evaluate_all(source="tick")
        self.hass.states.async_set(self.ent.entity_id, "on")
        sid = self.subentry.subentry_id
        self.engine._audit_diff("state_event", {sid: "warning"}, {sid: "notify.persist"})
        rows = self.runtime.audit_ring.records
        self.assertEqual(1, len(rows))
        self.assertEqual("notify.persist", rows[0]["action"])
        self.assertEqual("warning", rows[0]["severity"])

    async def test_test_rule_writes_audit_row(self):
        self._rules([rule()])
        self.assertTrue(await self.engine.test_rule("rule-1"))
        rows = self.runtime.audit_ring.records
        self.assertEqual(1, len(rows))
        self.assertEqual("test", rows[0]["source"])
        self.assertEqual("demo_alert.fire", rows[0]["action"])
        # no target → falls back to the first device's rep entity
        self.assertEqual(self.ent.entity_id, rows[0]["entity_id"])

    async def test_audit_persists_across_runtime_reload(self):
        # docs/03 M6 acceptance: 重啟後保留 — a fresh runtime + audit_load
        # reads the ledger back from disk.
        self.runtime.audit_append({
            "ts": datetime.now(UTC).isoformat(),
            "entity_id": self.ent.entity_id,
            "device_id": self.subentry.subentry_id,
            "old_value": "", "new_value": "on",
            "severity": "", "action": "", "source": "tick",
        })
        self.assertEqual(1, len(self.runtime.audit_ring))
        runtime2 = CenterRuntime(self.hass, self.entry)
        runtime2.audit_load()
        self.assertEqual(1, len(runtime2.audit_ring))
        self.assertEqual("on", runtime2.audit_ring.records[0]["new_value"])

    async def test_runtime_reads_groups_and_retention(self):
        entry = self.make_entry("Groups", options={
            CONF_GROUPS: {"g1": {"name": "A 區"}},
            CONF_AUDIT_RETENTION_DAYS: 30,
        })
        runtime = CenterRuntime(self.hass, entry)
        self.assertEqual({"g1": {"name": "A 區"}}, runtime.groups)
        self.assertEqual(30, runtime.audit_retention_days)
        # Corrupt definitions degrade: no groups, default retention.
        entry2 = self.make_entry("Groups2", options={
            CONF_GROUPS: {"Bad Id": {"name": "x"}},
            CONF_AUDIT_RETENTION_DAYS: "abc",
        })
        runtime2 = CenterRuntime(self.hass, entry2)
        self.assertEqual({}, runtime2.groups)
        self.assertEqual(90, runtime2.audit_retention_days)


if __name__ == "__main__":
    unittest.main()