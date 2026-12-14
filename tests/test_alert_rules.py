"""Alert rule model validation (M5, docs/03 §3.2; lineage-repo bounded-JSON patterns)."""

from __future__ import annotations

import unittest

from custom_components.uninus_device_monitor_center.alert_rules import (
    DEFAULT_COOLDOWN_SECONDS,
    MAX_ALERT_RULES,
    MAX_COOLDOWN_SECONDS,
    validate_alert_rule,
    validate_alert_rules,
)
from custom_components.uninus_device_monitor_center.records import RecordError


def rule(**overrides):
    base = {
        "id": "abc123",
        "severity": "offline",
        "service": "demo_alert.fire",
        "target": {},
        "data": {},
        "cooldown_seconds": 1800,
        "enabled": True,
    }
    base.update(overrides)
    return base


class SingleRuleTests(unittest.TestCase):
    def test_valid_rule_normalized_with_defaults(self):
        raw = rule()
        del raw["cooldown_seconds"]
        del raw["enabled"]
        out = validate_alert_rule(raw)
        self.assertEqual(DEFAULT_COOLDOWN_SECONDS, out["cooldown_seconds"])
        self.assertIs(True, out["enabled"])
        self.assertEqual("offline", out["severity"])  # offline IS a valid trigger

    def test_all_trigger_levels_valid(self):
        for severity in ("normal", "info", "warning", "critical", "offline"):
            out = validate_alert_rule(rule(severity=severity))
            self.assertEqual(severity, out["severity"])

    def test_invalid_severity(self):
        with self.assertRaises(RecordError) as ctx:
            validate_alert_rule(rule(severity="apocalypse"))
        self.assertEqual("invalid_severity", ctx.exception.reason)

    def test_service_shape(self):
        validate_alert_rule(rule(service="notify.persist"))  # ok shape
        for service in ("", "notify", "Notify.x", "notify.", "notify.x y", "x" * 256):
            with self.assertRaises(RecordError, msg=repr(service)) as ctx:
                validate_alert_rule(rule(service=service))
            self.assertEqual("invalid_service", ctx.exception.reason)

    def test_invalid_rule_shapes(self):
        for raw in (None, ["list"], 42):
            with self.assertRaises(RecordError) as ctx:
                validate_alert_rule(raw)
            self.assertEqual("invalid_alert_rule", ctx.exception.reason)

    def test_unexpected_key(self):
        with self.assertRaises(RecordError) as ctx:
            validate_alert_rule(rule(bogus=1))
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_invalid_id(self):
        for rule_id in ("", "Bad Id", "x" * 65, None):
            with self.assertRaises(RecordError, msg=repr(rule_id)) as ctx:
                validate_alert_rule(rule(id=rule_id))
            self.assertEqual("invalid_alert_rule", ctx.exception.reason)

    def test_target_lists_and_id_shapes(self):
        out = validate_alert_rule(
            rule(target={"entity_id": ["sensor.a", "sensor.b"], "device_id": ["abc123"],
                         "area_id": ["area-1"], "label_id": ["lab_1"]})
        )
        self.assertEqual(["sensor.a", "sensor.b"], out["target"]["entity_id"])
        # a single string coerces to a list
        out = validate_alert_rule(rule(target={"entity_id": "sensor.a"}))
        self.assertEqual(["sensor.a"], out["target"]["entity_id"])
        # entity registry uuids are valid entity targets (Core target schema)
        validate_alert_rule(rule(target={"entity_id": ["a" * 32]}))

    def test_target_rejections(self):
        cases = (
            {"entity_id": ["Sensor A"]},          # bad entity shape
            {"entity_id": ["sensor."]},            # bad entity shape
            {"device_id": ["bad id!"]},            # bad registry id
            {"zone_id": ["x"]},                    # unknown field
            {"entity_id": [f"sensor.e{i}" for i in range(MAX_ALERT_RULES + 1)]},  # too many
            "not-a-dict",
        )
        for target in cases:
            with self.assertRaises(RecordError, msg=repr(target)) as ctx:
                validate_alert_rule(rule(target=target))
            self.assertEqual("invalid_target", ctx.exception.reason)

    def test_data_rejections(self):
        deep: dict = {"j": 1}
        for key in "ihgfedcba":  # depth > 8
            deep = {key: deep}
        cases = (
            "not-a-dict",
            {"message": "{{ template }}"},
            {"message": "{% raw %}"},
            {"message": "{# comment #}"},
            {"bad": float("nan")},
            {"bad": float("inf")},
            {"deep": deep},
            {f"k{i}": i for i in range(600)},  # node cap
            {"big": "x" * 17000},  # byte cap
        )
        for data in cases:
            with self.assertRaises(RecordError, msg=repr(data)[:60]) as ctx:
                validate_alert_rule(rule(data=data))
            self.assertEqual("invalid_data", ctx.exception.reason)

    def test_data_target_overlap_rejected(self):
        # dispatch merges {**data, **target} — overlapping keys would corrupt it
        with self.assertRaises(RecordError) as ctx:
            validate_alert_rule(
                rule(target={"entity_id": ["sensor.a"]}, data={"entity_id": ["oops"]})
            )
        self.assertEqual("invalid_data", ctx.exception.reason)

    def test_cooldown_bounds_and_types(self):
        validate_alert_rule(rule(cooldown_seconds=0))
        validate_alert_rule(rule(cooldown_seconds=MAX_COOLDOWN_SECONDS))
        for cooldown in (-1, MAX_COOLDOWN_SECONDS + 1, 1.5, "300", None, True):
            with self.assertRaises(RecordError, msg=repr(cooldown)) as ctx:
                validate_alert_rule(rule(cooldown_seconds=cooldown))
            self.assertEqual("invalid_cooldown", ctx.exception.reason)

    def test_enabled_must_be_bool(self):
        for enabled in ("true", 1, None):
            with self.assertRaises(RecordError, msg=repr(enabled)) as ctx:
                validate_alert_rule(rule(enabled=enabled))
            self.assertEqual("invalid_alert_rule", ctx.exception.reason)


class RuleListTests(unittest.TestCase):
    def test_none_yields_empty_list(self):
        self.assertEqual([], validate_alert_rules(None))

    def test_non_list_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_alert_rules({"id": "x"})
        self.assertEqual("invalid_alert_rules", ctx.exception.reason)

    def test_cap_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_alert_rules([rule(id=f"r{i}") for i in range(MAX_ALERT_RULES + 1)])
        self.assertEqual("invalid_alert_rules", ctx.exception.reason)

    def test_order_preserved_verbatim(self):
        rules = validate_alert_rules(
            [rule(id="r1", severity="warning"), rule(id="r2", severity="critical")]
        )
        self.assertEqual(["r1", "r2"], [item["id"] for item in rules])

    def test_empty_list_round_trips(self):
        self.assertEqual([], validate_alert_rules([]))


if __name__ == "__main__":
    unittest.main()