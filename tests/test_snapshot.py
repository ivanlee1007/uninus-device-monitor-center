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
             "value": None, "available": False, "last_changed": None},
            slot,
        )
        state = SimpleNamespace(state="unavailable", attributes={}, last_changed=_AWARE)
        slot = project_entity("sensor.a", "state", None, lambda eid: state, lambda eid: True)
        self.assertFalse(slot["available"])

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
            entity_name_provider=lambda eid: f"name-{eid}",
        )

    def _centers(self):
        record = make_record(
            labels=(LabelRecord(entity_id="sensor.b", mode="attribute", attribute="battery"),)
        )
        invalid = [{"subentry_id": "bad", "reason": "invalid_mode"}]
        return [
            ("entry-b", "第二中心", [record], []),
            ("entry-a", "第一中心", [make_record(subentry_id="sub-0")], invalid),
        ]

    def test_full_projection_and_totals(self):
        snapshot = build_snapshot(self._centers(), now=_AWARE, **self.providers)
        self.assertEqual(1, snapshot["schema_version"])
        self.assertEqual(_AWARE.isoformat(), snapshot["generated_at"])
        self.assertEqual(["entry-a", "entry-b"], [c["entry_id"] for c in snapshot["centers"]])
        self.assertEqual(
            {"devices": 2, "labels": 1, "entities": 3, "invalid": 1}, snapshot["totals"]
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


if __name__ == "__main__":
    unittest.main()