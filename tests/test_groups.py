"""Group model + subentry membership (M6, docs/03 §2.1)."""

from __future__ import annotations

import unittest

from custom_components.uninus_device_monitor_center.const import CONF_GROUP_ID
from custom_components.uninus_device_monitor_center.groups import (
    group_name_for,
    validate_groups,
)
from custom_components.uninus_device_monitor_center.records import (
    DeviceRecord,
    RecordError,
    validate_core_payload,
)


class ValidateGroupsTests(unittest.TestCase):
    def test_none_yields_empty(self):
        self.assertEqual({}, validate_groups(None))

    def test_valid_map_preserves_order(self):
        raw = {"grp_b": {"name": "二棚"}, "grp_a": {"name": "A 區"}}
        out = validate_groups(raw)
        self.assertEqual(["grp_b", "grp_a"], list(out))
        self.assertEqual("二棚", out["grp_b"]["name"])

    def test_invalid_id(self):
        for gid in ("Bad Id", "x" * 65, ""):
            with self.assertRaises(RecordError, msg=repr(gid)):
                validate_groups({gid: {"name": "n"}})
        # non-str keys are rejected by the isinstance check (note: "42" IS a
        # valid id — the pattern allows digits — so the int key is the case)
        with self.assertRaises(RecordError):
            validate_groups({42: {"name": "n"}})

    def test_invalid_name(self):
        for name in ("", "   ", "x" * 121, 42, None):
            with self.assertRaises(RecordError, msg=repr(name)):
                validate_groups({"g1": {"name": name}})

    def test_unexpected_key_in_group(self):
        with self.assertRaises(RecordError) as ctx:
            validate_groups({"g1": {"name": "n", "extra": 1}})
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_non_mapping_rejected(self):
        for raw in ("groups", ["list"], 42):
            with self.assertRaises(RecordError):
                validate_groups(raw)

    def test_group_shape_rejected(self):
        for raw in ({"g1": "name"}, {"g1": None}, {"g1": []}):
            with self.assertRaises(RecordError):
                validate_groups(raw)


class GroupNameResolutionTests(unittest.TestCase):
    def test_existing_dangling_and_empty(self):
        groups = validate_groups({"g1": {"name": "A 區"}})
        self.assertEqual("A 區", group_name_for(groups, "g1"))
        self.assertIsNone(group_name_for(groups, "deleted-group"))  # dangling
        self.assertIsNone(group_name_for(groups, None))
        self.assertIsNone(group_name_for(groups, ""))


class SubentryMembershipTests(unittest.TestCase):
    @staticmethod
    def core(**overrides):
        base = {
            "name": "UM",
            "device_id": "dev-1",
            "rep_entity": "sensor.a",
            "rep_mode": "state",
            "rep_attribute": None,
            "labels": [],
        }
        base.update(overrides)
        return base

    def test_missing_group_id_defaults_none(self):
        out = validate_core_payload(self.core())
        self.assertIsNone(out[CONF_GROUP_ID])

    def test_valid_and_dangling_group_id_accepted(self):
        self.assertEqual("g1", validate_core_payload(self.core(group_id="g1"))[CONF_GROUP_ID])
        # dangling (group deleted later) is a valid stored value
        self.assertEqual(
            "gone", validate_core_payload(self.core(group_id="gone"))[CONF_GROUP_ID]
        )

    def test_malformed_group_id_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(self.core(group_id="Bad Id"))
        self.assertEqual("invalid_group_id", ctx.exception.reason)

    def test_device_record_carries_group_id(self):
        rec = DeviceRecord.from_subentry("sub-1", "T", self.core(group_id="g1"))
        self.assertEqual("g1", rec.group_id)
        rec2 = DeviceRecord.from_subentry("sub-2", "T", self.core())
        self.assertIsNone(rec2.group_id)


if __name__ == "__main__":
    unittest.main()