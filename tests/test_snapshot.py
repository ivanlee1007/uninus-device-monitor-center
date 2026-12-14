"""Pure snapshot builder rules (docs/03 §3.4): bounded scalars, permission
filtering before state reads, timestamp normalization, and narrowing-only
filters. No Home Assistant imports are exercised here by design.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone, tzinfo
from types import SimpleNamespace

from custom_components.uninus_device_monitor_center.records import DeviceRecord, LabelRecord
from custom_components.uninus_device_monitor_center.snapshot import (
    build_snapshot,
    iso_timestamp,
    project_device,
    project_entity,
    scalarize,
)

_AWARE = datetime(2026, 12, 14, 8, 30, 0, tzinfo=timezone(timedelta(hours=8)))


def make_record(
    subentry_id: str = "sub-1",
    name: str | None = "水桶 A",
    device_id: str = "dev-1",
    rep_entity: str = "sensor.a",
    rep_mode: str = "state",
    rep_attribute: str | None = None,
    labels: tuple[LabelRecord, ...] = (),
    group_id: str | None = None,
) -> DeviceRecord:
    return DeviceRecord(
        subentry_id=subentry_id,
        title=name or "Device",
        name=name,
        device_id=device_id,
        rep_entity=rep_entity,
        rep_mode=rep_mode,
        rep_attribute=rep_attribute,
        labels=labels,
        group_id=group_id,
    )


class ScalarizeTests(unittest.TestCase):
    def test_bounds_and_types(self):
        self.assertIsNone(scalarize(None))
        self.assertTrue(scalarize(True))
        self.assertEqual(42, scalarize(42))
        self.assertEqual(1.5, scalarize(1.5))
        self.assertIsNone(scalarize(float("nan")))
        self.assertIsNone(scalarize(float("inf")))
        self.assertEqual("ab", scalarize("abc"[:2]))
        self.assertEqual(200, len(scalarize("x" * 500)))
        self.assertIsNone(scalarize({"nested": "dict"}))
        self.assertIsNone(scalarize(["list"]))
        self.assertIsNone(scalarize(_AWARE))


class IsoTimestampTests(unittest.TestCase):
    def test_only_fully_valid_timestamps_emit(self):
        self.assertEqual(_AWARE.isoformat(), iso_timestamp(_AWARE))
        self.assertIsNone(iso_timestamp(datetime(2026, 12, 14, 8, 30)))  # naive
        self.assertIsNone(iso_timestamp("2026-12-14T08:30:00"))  # not a datetime

        class _BrokenTz(tzinfo):
            def utcoffset(self, _dt):
                return None

            def tzname(self, _dt):
                return None

            def dst(self, _dt):
                return None

        broken = datetime(2026, 12, 14, tzinfo=_BrokenTz())
        self.assertIsNone(iso_timestamp(broken))


class ProjectEntityTests(unittest.TestCase):
    def test_permission_filter_happens_before_state_read(self):
        reads: list[str] = []

        def state_provider(entity_id: str):
            reads.append(entity_id)
            return SimpleNamespace(state="on", attributes={}, last_changed=_AWARE)

        slot = project_entity("sensor.a", "state", None, state_provider, lambda eid: False)
        self.assertIsNone(slot)
        self.assertEqual([], reads)

    def test_missing_and_unavailable_states(self):
        slot = project_entity("sensor.a", "state", None, lambda eid: None, lambda eid: True)
        self.assertEqual(
            {"entity_id": "sensor.a", "entity_name": None, "mode": "state", "attribute": None,
             "value": None, "unit": None, "available": False, "last_changed": None,
             "severity": {"level": "offline", "color": "#78909c", "reason": "state_missing"}},
            slot,
        )
        state = SimpleNamespace(state="unavailable", attributes={}, last_changed=_AWARE)
        slot = project_entity("sensor.a", "state", None, lambda eid: state, lambda eid: True)
        self.assertFalse(slot["available"])
        self.assertEqual("offline", slot["severity"]["level"])
        self.assertEqual("state_unavailable", slot["severity"]["reason"])

    def test_modes_and_attribute_extraction(self):
        state = SimpleNamespace(
            state="ok", attributes={"battery": 88, "blob": {"x": 1}}, last_changed=_AWARE
        )
        state_slot = project_entity("sensor.a", "state", None, lambda eid: state, lambda eid: True)
        self.assertEqual("ok", state_slot["value"])
        attr_slot = project_entity(
            "sensor.a", "attribute", "battery", lambda eid: state, lambda eid: True
        )
        self.assertEqual(88, attr_slot["value"])
        nested = project_entity(
            "sensor.a", "attribute", "blob", lambda eid: state, lambda eid: True
        )
        self.assertIsNone(nested["value"])  # containers never embedded
        name_slot = project_entity(
            "sensor.a", "name_only", None, lambda eid: state, lambda eid: True
        )
        self.assertIsNone(name_slot["value"])
        self.assertEqual(_AWARE.isoformat(), state_slot["last_changed"])
        # No rules configured → readable state is normal (never "unknown-as-off").
        self.assertEqual("normal", state_slot["severity"]["level"])
        self.assertEqual("no_rule", state_slot["severity"]["reason"])


class ProjectDeviceTests(unittest.TestCase):
    def test_name_fallback_and_label_filtering(self):
        labels = (
            LabelRecord(entity_id="sensor.keep", mode="state", attribute=None),
            LabelRecord(entity_id="sensor.secret", mode="state", attribute=None),
        )
        record = make_record(name=None, labels=labels, rep_mode="name_only")
        state = SimpleNamespace(state="on", attributes={}, last_changed=_AWARE)
        projected = project_device(
            record,
            lambda did: {"name": "UM-R2001A", "manufacturer": "UNiNUS", "model": "R2"},
            lambda eid: state,
            lambda eid: eid != "sensor.secret",
        )
        self.assertEqual("Device", projected["name"])  # title fallback when name blank
        self.assertEqual("UM-R2001A", projected["device_name"])
        self.assertEqual(["sensor.keep"], [slot["entity_id"] for slot in projected["labels"]])


class BuildSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.state = SimpleNamespace(state="on", attributes={"battery": 5}, last_changed=_AWARE)

        def device_name_provider(did):
            return {"name": "UM-R2001A_40", "manufacturer": "UNiNUS", "model": None}

        self.providers = dict(
            device_name_provider=device_name_provider,
            state_provider=lambda eid: self.state,
            can_read=lambda eid: True,
            entity_meta_provider=lambda eid: {
                "name": f"name-{eid}",
                "domain": eid.split(".")[0],
                "device_class": None,
            },
        )

    def _centers(self):
        record = make_record(
            labels=(LabelRecord(entity_id="sensor.b", mode="attribute", attribute="battery"),)
        )
        invalid = [{"subentry_id": "bad", "reason": "invalid_mode"}]
        return [
            ("entry-b", "第二中心", [record], [], [], [], []),
            ("entry-a", "第一中心", [make_record(subentry_id="sub-0")], invalid, [], [], []),
        ]

    def test_full_projection_and_totals(self):
        snapshot = build_snapshot(self._centers(), now=_AWARE, **self.providers)
        self.assertEqual(1, snapshot["schema_version"])
        self.assertEqual(_AWARE.isoformat(), snapshot["generated_at"])
        self.assertEqual(["entry-a", "entry-b"], [c["entry_id"] for c in snapshot["centers"]])
        self.assertEqual(
            {"devices": 2, "labels": 1, "entities": 3, "invalid": 1,
             "severity": {"normal": 2, "info": 0, "warning": 0, "critical": 0, "offline": 0},
             "alerts": 0},
            snapshot["totals"],
        )
        first = snapshot["centers"][0]["devices"][0]
        self.assertEqual("sensor.a", first["rep"]["entity_id"])
        self.assertEqual("name-sensor.a", first["rep"]["entity_name"])
        self.assertEqual("on", first["rep"]["value"])
        second = snapshot["centers"][1]["devices"][0]
        self.assertEqual(5, second["labels"][0]["value"])
        self.assertEqual("name-sensor.b", second["labels"][0]["entity_name"])
        self.assertEqual(1, snapshot["centers"][0]["counts"]["invalid"])

    def test_entry_and_device_filters_only_narrow(self):
        narrowed = build_snapshot(
            self._centers(), entry_id="entry-b", now=_AWARE, **self.providers
        )
        self.assertEqual(["entry-b"], [c["entry_id"] for c in narrowed["centers"]])
        empty = build_snapshot(
            self._centers(), device_ids=[], now=_AWARE, **self.providers
        )
        self.assertEqual(0, empty["totals"]["devices"])
        only = build_snapshot(
            self._centers(), device_ids=["dev-1"], now=_AWARE, **self.providers
        )
        self.assertEqual(2, only["totals"]["devices"])  # both records use dev-1

    def test_unreadable_entities_drop_from_counts(self):
        snapshot = build_snapshot(
            self._centers(),
            now=_AWARE,
            **{**self.providers, "can_read": lambda eid: eid == "sensor.a"},
        )
        center_b = snapshot["centers"][1]
        self.assertEqual([], center_b["devices"][0]["labels"])
        self.assertEqual(1, center_b["counts"]["entities"])  # rep only


class SeverityProjectionTests(unittest.TestCase):
    """M3: each center's ordered rules drive slot + device severity."""

    def setUp(self):
        self.state = SimpleNamespace(state="on", attributes={"battery": 5}, last_changed=_AWARE)
        self.providers = dict(
            device_name_provider=lambda did: {
                "name": "UM-R2001A_40", "manufacturer": "UNiNUS", "model": None,
            },
            state_provider=lambda eid: self.state,
            can_read=lambda eid: True,
            entity_meta_provider=lambda eid: {
                "name": f"name-{eid}",
                "domain": eid.split(".")[0],
                "device_class": None,
            },
        )

    @staticmethod
    def _rule(cond_type, value, severity="warning", color="#ef6c00"):
        return {
            "condition": {"type": cond_type, "value": value},
            "severity": severity,
            "color": color,
        }

    def _build(self, record, rules=(), display_order=(), **provider_over):
        providers = {**self.providers, **provider_over}
        return build_snapshot(
            [("entry-a", "A", [record], [], list(rules), list(display_order), [])],
            now=_AWARE,
            **providers,
        )

    def test_domain_rule_first_hit_and_device_aggregation(self):
        rules = [
            self._rule("domain", "sensor", "warning"),
            self._rule("domain", "sensor", "critical", "#c62828"),  # shadowed
        ]
        device = self._build(make_record(), rules)["centers"][0]["devices"][0]
        rep_sev = device["rep"]["severity"]
        self.assertEqual("warning", rep_sev["level"])
        self.assertEqual("#ef6c00", rep_sev["color"])
        self.assertEqual("rule_matched#0", rep_sev["reason"])
        self.assertEqual("warning", device["severity"]["level"])
        self.assertEqual("#ef6c00", device["severity"]["color"])

    def test_device_class_rule_matches_registry_meta(self):
        rules = [self._rule("device_class", "battery", "critical", "#c62828")]
        meta = lambda eid: {  # noqa: E731 - fixture lambda
            "name": eid, "domain": "sensor", "device_class": "battery",
        }
        device = self._build(make_record(), rules, entity_meta_provider=meta)[
            "centers"
        ][0]["devices"][0]
        self.assertEqual("critical", device["rep"]["severity"]["level"])
        self.assertEqual("rule_matched#0", device["rep"]["severity"]["reason"])

    def test_unavailable_overrides_rules_and_custom_levels(self):
        states = {"sensor.a": "on", "sensor.b": "unavailable"}
        provider = lambda eid: SimpleNamespace(  # noqa: E731 - fixture lambda
            state=states.get(eid, "on"), attributes={}, last_changed=_AWARE
        )
        rules = [self._rule("domain", "sensor", "warning")]
        record = make_record(
            labels=(
                LabelRecord(
                    entity_id="sensor.b", mode="state", attribute=None, severity="critical"
                ),
            )
        )
        device = self._build(record, rules, state_provider=provider)["centers"][0][
            "devices"
        ][0]
        label_sev = device["labels"][0]["severity"]
        self.assertEqual("offline", label_sev["level"])  # custom critical loses
        self.assertEqual("state_unavailable", label_sev["reason"])
        self.assertEqual("offline", device["severity"]["level"])  # worst wins

    def test_custom_label_severity_when_readable(self):
        record = make_record(
            labels=(
                LabelRecord(
                    entity_id="sensor.b", mode="state", attribute=None, severity="warning"
                ),
            )
        )
        device = self._build(record)["centers"][0]["devices"][0]
        label_sev = device["labels"][0]["severity"]
        self.assertEqual("warning", label_sev["level"])
        self.assertEqual("label_custom", label_sev["reason"])
        self.assertEqual("#ef6c00", label_sev["color"])  # canonical palette

    def test_filtered_slots_carry_no_severity(self):
        rules = [self._rule("domain", "sensor", "warning")]
        snapshot = self._build(
            make_record(
                labels=(
                    LabelRecord(entity_id="sensor.b", mode="state", attribute=None),
                )
            ),
            rules,
            can_read=lambda eid: eid == "sensor.a",
        )
        device = snapshot["centers"][0]["devices"][0]
        self.assertEqual([], device["labels"])
        self.assertEqual("warning", device["rep"]["severity"]["level"])
        self.assertEqual(1, snapshot["totals"]["severity"]["warning"])


class DisplayOrderTests(unittest.TestCase):
    """M4: the entry-options display_order permutes device output (docs/02 §8)."""

    def setUp(self):
        self.state = SimpleNamespace(
            state="on", attributes={"unit_of_measurement": "%"}, last_changed=_AWARE
        )
        self.providers = dict(
            device_name_provider=lambda did: {
                "name": "UM", "manufacturer": None, "model": None,
            },
            state_provider=lambda eid: self.state,
            can_read=lambda eid: True,
            entity_meta_provider=lambda eid: {
                "name": eid, "domain": eid.split(".")[0], "device_class": None,
            },
        )

    def _records(self):
        return [
            make_record(subentry_id="sub-a"),
            make_record(subentry_id="sub-b"),
            make_record(subentry_id="sub-c"),
        ]

    def _ids(self, order):
        snapshot = build_snapshot(
            [("entry-a", "A", self._records(), [], [], list(order), [])],
            now=_AWARE,
            **self.providers,
        )
        return [d["subentry_id"] for d in snapshot["centers"][0]["devices"]]

    def test_listed_ids_lead_in_given_order_rest_append_stably(self):
        self.assertEqual(["sub-c", "sub-a", "sub-b"], self._ids(["sub-c", "sub-a"]))

    def test_unknown_and_duplicate_order_entries_are_tolerated(self):
        self.assertEqual(["sub-a", "sub-b", "sub-c"], self._ids(["ghost", "sub-a", "sub-a"]))

    def test_empty_order_keeps_stable_default(self):
        self.assertEqual(["sub-a", "sub-b", "sub-c"], self._ids([]))

    def test_unit_rides_readable_state_slots_as_bounded_text(self):
        snapshot = build_snapshot(
            [("entry-a", "A", self._records()[:1], [], [], [], [])],
            now=_AWARE,
            **self.providers,
        )
        rep = snapshot["centers"][0]["devices"][0]["rep"]
        self.assertEqual("%", rep["unit"])
        missing = project_entity(
            "sensor.a", "state", None, lambda eid: None, lambda eid: True
        )
        self.assertIsNone(missing["unit"])


class AlertProjectionTests(unittest.TestCase):
    """M5: rules bound to each device's current level ride the snapshot."""

    def setUp(self):
        self.state = SimpleNamespace(state="on", attributes={}, last_changed=_AWARE)
        self.providers = dict(
            device_name_provider=lambda did: {
                "name": "UM", "manufacturer": None, "model": None,
            },
            state_provider=lambda eid: self.state,
            can_read=lambda eid: True,
            entity_meta_provider=lambda eid: {
                "name": eid, "domain": eid.split(".")[0], "device_class": None,
            },
        )

    def _rules(self):
        return [
            {"id": "r1", "severity": "normal", "service": "demo.fire",
             "target": {"entity_id": ["sensor.a", "sensor.b", "sensor.c"]},
             "data": {}, "cooldown_seconds": 0, "enabled": True},
            {"id": "r2", "severity": "normal", "service": "demo.off",
             "target": {}, "data": {}, "cooldown_seconds": 0, "enabled": False},
            {"id": "r3", "severity": "offline", "service": "demo.other",
             "target": {}, "data": {}, "cooldown_seconds": 0, "enabled": True},
        ]

    def _snapshot(self, rules):
        record = make_record(subentry_id="sub-a")
        return build_snapshot(
            [("entry-a", "A", [record], [], [], [], rules)],
            now=_AWARE,
            **self.providers,
        )

    def test_matched_rules_active_count_and_summary(self):
        snapshot = self._snapshot(self._rules())
        device = snapshot["centers"][0]["devices"][0]
        # device level is normal → r1+r2 match; r3 (offline) does not
        self.assertEqual(1, device["alerts"]["active"])
        ids = [rule["id"] for rule in device["alerts"]["rules"]]
        self.assertEqual(["r1", "r2"], ids)
        r1 = device["alerts"]["rules"][0]
        self.assertEqual("demo.fire", r1["service"])
        self.assertTrue(r1["enabled"])
        self.assertFalse(device["alerts"]["rules"][1]["enabled"])
        # bounded summary: ≤2 ids + overflow count
        self.assertEqual("entity_id:sensor.a,sensor.b+1", r1["target_summary"])
        self.assertEqual(1, snapshot["centers"][0]["counts"]["alerts"])
        self.assertEqual(1, snapshot["totals"]["alerts"])

    def test_no_rules_yields_empty_alert_block(self):
        snapshot = self._snapshot([])
        device = snapshot["centers"][0]["devices"][0]
        self.assertEqual({"active": 0, "rules": []}, device["alerts"])
        self.assertEqual(0, snapshot["totals"]["alerts"])


class GroupAuditProjectionTests(unittest.TestCase):
    """M6: group membership + recent-audit subset ride the snapshot."""

    def setUp(self):
        self.state = SimpleNamespace(state="on", attributes={}, last_changed=_AWARE)
        self.providers = dict(
            device_name_provider=lambda did: {
                "name": "UM", "manufacturer": None, "model": None,
            },
            state_provider=lambda eid: self.state,
            can_read=lambda eid: True,
            entity_meta_provider=lambda eid: {
                "name": eid, "domain": eid.split(".")[0], "device_class": None,
            },
        )

    def _snapshot(self, record, groups=None, audit=None):
        return build_snapshot(
            [("entry-a", "A", [record], [], [], [], [])],
            now=_AWARE,
            groups_by_center=groups,
            audit_by_device=audit,
            **self.providers,
        )

    def test_group_resolves_name_and_dangling_degrades(self):
        groups = {"entry-a": {"g1": {"name": "A 區"}}}
        snap = self._snapshot(
            make_record(subentry_id="sub-a", group_id="g1"), groups=groups
        )
        device = snap["centers"][0]["devices"][0]
        self.assertEqual({"id": "g1", "name": "A 區"}, device["group"])
        # Dangling group id → empty name, never bricks the device row.
        snap2 = self._snapshot(
            make_record(subentry_id="sub-a", group_id="gone"), groups=groups
        )
        self.assertEqual(
            {"id": "gone", "name": ""}, snap2["centers"][0]["devices"][0]["group"]
        )

    def test_no_groups_projects_empty(self):
        snap = self._snapshot(make_record())
        self.assertEqual(
            {"id": "", "name": ""}, snap["centers"][0]["devices"][0]["group"]
        )

    def test_audit_rows_pass_through_and_default_empty(self):
        rows = [{
            "ts": "2026-12-14T12:00:00+00:00", "entity_id": "sensor.a",
            "device_id": "sub-a", "old_value": "on", "new_value": "off",
            "severity": "warning", "action": "", "source": "tick",
        }]
        snap = self._snapshot(
            make_record(subentry_id="sub-a"), audit={"entry-a": {"sub-a": rows}}
        )
        self.assertEqual(
            rows, snap["centers"][0]["devices"][0]["audit"]["rows"]
        )
        # A device without rows projects an empty list.
        snap2 = self._snapshot(
            make_record(subentry_id="sub-b"), audit={"entry-a": {"sub-a": rows}}
        )
        self.assertEqual([], snap2["centers"][0]["devices"][0]["audit"]["rows"])


if __name__ == "__main__":
    unittest.main()