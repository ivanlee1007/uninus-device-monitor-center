"""Severity rule model validation (docs/03 §2.1: ordered, first-hit-wins)."""

from __future__ import annotations

import unittest

from custom_components.uninus_device_monitor_center.records import RecordError
from custom_components.uninus_device_monitor_center.severity_rules import (
    validate_severity_rule,
    validate_severity_rules,
)


def rule(cond_type="domain", value="sensor", severity="warning", color="#ef6c00",
         threshold=None):
    out = {
        "condition": {"type": cond_type, "value": value},
        "severity": severity,
        "color": color,
    }
    if threshold is not None:
        out["threshold"] = threshold
    return out


class SingleRuleTests(unittest.TestCase):
    def test_valid_rule_normalized(self):
        out = validate_severity_rule(rule(value=" SENSOR ", color="#ABCDEF"))
        self.assertEqual(
            {"condition": {"type": "domain", "value": "sensor"},
             "severity": "warning", "color": "#abcdef"},
            out,
        )

    def test_device_class_condition_valid(self):
        out = validate_severity_rule(rule(cond_type="device_class", value="battery"))
        self.assertEqual("device_class", out["condition"]["type"])

    def test_non_mapping_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(["not", "a", "rule"])
        self.assertEqual("invalid_rule", ctx.exception.reason)

    def test_unexpected_top_level_key(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule({**rule(), "extra": 1})
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_missing_condition(self):
        raw = rule()
        del raw["condition"]
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(raw)
        self.assertEqual("invalid_condition", ctx.exception.reason)

    def test_unexpected_condition_key(self):
        raw = rule()
        raw["condition"]["bogus"] = 1
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(raw)
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_invalid_condition_type(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(rule(cond_type="bogus"))
        self.assertEqual("invalid_condition_type", ctx.exception.reason)

    def test_entity_id_condition_type_valid(self):
        out = validate_severity_rule(rule(cond_type="entity_id", value="sensor.p130"))
        self.assertEqual("entity_id", out["condition"]["type"])
        self.assertEqual("sensor.p130", out["condition"]["value"])

    def test_entity_id_value_requires_single_dot(self):
        # "sensor" alone is a domain, not an entity_id; exactly one dot required.
        for value in ("sensor", "sensor.", ".p130", "sensor p130", "sensor.a.b"):
            with self.assertRaises(RecordError, msg=repr(value)) as ctx:
                validate_severity_rule(rule(cond_type="entity_id", value=value))
            self.assertEqual("invalid_condition_value", ctx.exception.reason)

    def test_invalid_condition_values(self):
        for value in ("", "   ", "sensor x", "sensor-x", "a" * 65, 42):
            with self.assertRaises(RecordError, msg=repr(value)) as ctx:
                validate_severity_rule(rule(value=value))
            self.assertEqual("invalid_condition_value", ctx.exception.reason)

    def test_severity_must_be_user_selectable(self):
        for severity in ("offline", "bogus", "", None):
            with self.assertRaises(RecordError, msg=repr(severity)) as ctx:
                validate_severity_rule(rule(severity=severity))
            self.assertEqual("invalid_severity", ctx.exception.reason)

    def test_color_must_be_hex(self):
        for color in ("red", "#fff", "#12345gz", "", "#1234567", None):
            with self.assertRaises(RecordError, msg=repr(color)) as ctx:
                validate_severity_rule(rule(color=color))
            self.assertEqual("invalid_color", ctx.exception.reason)


class ThresholdTests(unittest.TestCase):
    def test_threshold_normalized_to_float(self):
        out = validate_severity_rule(
            rule(cond_type="device_class", value="signal_strength",
                 threshold={"op": "<", "value": "-80"})
        )
        self.assertEqual({"op": "<", "value": -80.0}, out["threshold"])

    def test_all_operators_valid(self):
        for op in ("<", "<=", ">", ">="):
            out = validate_severity_rule(rule(threshold={"op": op, "value": 5}))
            self.assertEqual(op, out["threshold"]["op"])

    def test_invalid_operator_rejected(self):
        for op in ("=", "==", "!<", "<>", "", None):
            with self.assertRaises(RecordError, msg=repr(op)) as ctx:
                validate_severity_rule(rule(threshold={"op": op, "value": -80}))
            self.assertEqual("invalid_threshold_op", ctx.exception.reason)

    def test_non_numeric_value_rejected(self):
        for value in ("abc", "", None, "80dBm", "1.2.3"):
            with self.assertRaises(RecordError, msg=repr(value)) as ctx:
                validate_severity_rule(rule(threshold={"op": "<", "value": value}))
            self.assertEqual("invalid_threshold_value", ctx.exception.reason)

    def test_unexpected_threshold_key(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(rule(threshold={"op": "<", "value": -80, "bogus": 1}))
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_threshold_must_be_mapping(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rule(rule(threshold="< -80"))
        self.assertEqual("invalid_threshold", ctx.exception.reason)

    def test_absent_threshold_omits_key(self):
        out = validate_severity_rule(rule())
        self.assertNotIn("threshold", out)


class RuleListTests(unittest.TestCase):
    def test_none_yields_empty_list(self):
        self.assertEqual([], validate_severity_rules(None))

    def test_non_list_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_severity_rules({"condition": {}})
        self.assertEqual("invalid_rules", ctx.exception.reason)

    def test_order_preserved_verbatim(self):
        rules = validate_severity_rules(
            [rule(value="switch", severity="critical"), rule(value="sensor")]
        )
        self.assertEqual(["switch", "sensor"], [r["condition"]["value"] for r in rules])

    def test_empty_list_round_trips(self):
        self.assertEqual([], validate_severity_rules([]))

    def test_threshold_rule_round_trips_in_list(self):
        rules = validate_severity_rules(
            [rule(cond_type="device_class", value="signal_strength",
                  threshold={"op": "<", "value": -80}, severity="critical")]
        )
        self.assertEqual(-80.0, rules[0]["threshold"]["value"])


if __name__ == "__main__":
    unittest.main()