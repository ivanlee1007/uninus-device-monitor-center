"""Pure severity evaluator contract (docs/02 §6, docs/03 §3.1).

Guards: first-hit-wins ordering, fixed offline outcomes (missing/unavailable),
unknown never treated as benign, custom label levels, device aggregation.
"""

from __future__ import annotations

import unittest

from custom_components.uninus_device_monitor_center.health import (
    aggregate_device_level,
    count_severities,
    evaluate_entity,
    normalized_state,
)

WARNING_RULE = {"condition": {"type": "domain", "value": "sensor"},
                "severity": "warning", "color": "#ef6c00"}
CRITICAL_RULE = {"condition": {"type": "domain", "value": "sensor"},
                 "severity": "critical", "color": "#c62828"}


class FixedOutcomeTests(unittest.TestCase):
    def test_missing_state_is_offline(self):
        result = evaluate_entity(state=None, domain="sensor", rules=[WARNING_RULE])
        self.assertEqual(
            {"level": "offline", "color": "#78909c", "reason": "state_missing"}, result
        )

    def test_unavailable_is_always_offline(self):
        # Rules AND custom levels both lose to the fixed offline outcome.
        for state in ("unavailable", "Unavailable", "  unavailable "):
            result = evaluate_entity(
                state=state, domain="sensor", rules=[WARNING_RULE], custom_level="critical"
            )
            self.assertEqual("offline", result["level"], state)
            self.assertEqual("state_unavailable", result["reason"])

    def test_unknown_floors_at_info_without_rules(self):
        for state in ("unknown", "", "   "):
            result = evaluate_entity(state=state, domain="sensor")
            self.assertEqual("info", result["level"], repr(state))
            self.assertEqual("state_unknown", result["reason"])
            self.assertEqual("#0288d1", result["color"])

    def test_unknown_still_honors_rule_hits(self):
        result = evaluate_entity(state="unknown", domain="sensor", rules=[WARNING_RULE])
        self.assertEqual("warning", result["level"])
        self.assertEqual("rule_matched#0", result["reason"])


class RuleMatchingTests(unittest.TestCase):
    def test_first_hit_wins(self):
        result = evaluate_entity(
            state="on", domain="sensor", rules=[WARNING_RULE, CRITICAL_RULE]
        )
        self.assertEqual("warning", result["level"])
        self.assertEqual("#ef6c00", result["color"])
        self.assertEqual("rule_matched#0", result["reason"])

    def test_domain_mismatch_falls_through(self):
        result = evaluate_entity(
            state="on", domain="switch", rules=[WARNING_RULE],
        )
        self.assertEqual("normal", result["level"])
        self.assertEqual("no_rule", result["reason"])

    def test_device_class_rule(self):
        rules = [{"condition": {"type": "device_class", "value": "battery"},
                  "severity": "critical", "color": "#c62828"}]
        hit = evaluate_entity(state="on", device_class="battery", rules=rules)
        self.assertEqual("critical", hit["level"])
        miss = evaluate_entity(state="on", device_class="temperature", rules=rules)
        self.assertEqual("normal", miss["level"])

    def test_domain_condition_never_matches_device_class_only(self):
        # A domain rule must not fire on device_class values and vice versa.
        result = evaluate_entity(
            state="on", domain="battery", device_class="sensor", rules=[WARNING_RULE]
        )
        self.assertEqual("normal", result["level"])

    def test_rule_without_color_falls_back_to_palette(self):
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "severity": "warning"}]
        result = evaluate_entity(state="on", domain="sensor", rules=rules)
        self.assertEqual("warning", result["level"])
        self.assertEqual("#ef6c00", result["color"])

    def test_malformed_rules_are_skipped_not_fatal(self):
        rules = [None, {"condition": "broken"}, WARNING_RULE]
        result = evaluate_entity(state="on", domain="sensor", rules=rules)
        self.assertEqual("warning", result["level"])


class CustomLevelTests(unittest.TestCase):
    def test_custom_level_applies_when_readable(self):
        result = evaluate_entity(state="on", custom_level="critical", rules=[WARNING_RULE])
        self.assertEqual("critical", result["level"])
        self.assertEqual("label_custom", result["reason"])
        self.assertEqual("#c62828", result["color"])

    def test_offline_is_not_a_user_choice(self):
        result = evaluate_entity(
            state="on", domain="sensor", custom_level="offline", rules=[WARNING_RULE]
        )
        self.assertEqual("warning", result["level"])  # falls through to rules
        self.assertNotEqual("label_custom", result["reason"])

    def test_garbage_custom_level_ignored(self):
        result = evaluate_entity(state="on", custom_level="apocalypse")
        self.assertEqual("normal", result["level"])


class AggregationTests(unittest.TestCase):
    @staticmethod
    def _sev(level):
        return {"level": level, "color": "#000000", "reason": "test"}

    def test_worst_level_wins(self):
        self.assertEqual(
            "offline",
            aggregate_device_level([self._sev("normal"), self._sev("critical"),
                                    self._sev("offline")])["level"],
        )
        self.assertEqual(
            "warning",
            aggregate_device_level([self._sev("info"), self._sev("warning")])["level"],
        )

    def test_empty_or_invalid_yields_none(self):
        self.assertIsNone(aggregate_device_level([]))
        self.assertIsNone(aggregate_device_level([None, {"level": "bogus"}]))

    def test_counts_per_level(self):
        devices = [
            {"severity": self._sev("normal")},
            {"severity": self._sev("normal")},
            {"severity": self._sev("offline")},
            {"severity": None},
        ]
        self.assertEqual(
            {"normal": 2, "info": 0, "warning": 0, "critical": 0, "offline": 1},
            count_severities(devices),
        )


class NormalizationTests(unittest.TestCase):
    def test_state_normalization(self):
        self.assertEqual("on", normalized_state(" ON "))
        self.assertEqual("", normalized_state(None))
        self.assertEqual("", normalized_state(42))


class EntityIdAndThresholdTests(unittest.TestCase):
    def test_entity_id_rule_matches_exact(self):
        rules = [{"condition": {"type": "entity_id", "value": "sensor.p130_wifi"},
                  "severity": "critical", "color": "#c62828"}]
        hit = evaluate_entity(state="-85", entity_id="sensor.p130_wifi", rules=rules)
        self.assertEqual("critical", hit["level"])
        self.assertEqual("rule_matched#0", hit["reason"])
        miss = evaluate_entity(state="-85", entity_id="sensor.other", rules=rules)
        self.assertEqual("normal", miss["level"])

    def test_threshold_below_matches(self):
        rules = [{"condition": {"type": "device_class", "value": "signal_strength"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        hit = evaluate_entity(state="-85", device_class="signal_strength", rules=rules)
        self.assertEqual("critical", hit["level"])

    def test_threshold_above_does_not_match(self):
        rules = [{"condition": {"type": "device_class", "value": "signal_strength"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        miss = evaluate_entity(state="-60", device_class="signal_strength", rules=rules)
        self.assertEqual("normal", miss["level"])

    def test_threshold_equality_boundary(self):
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "threshold": {"op": "<=", "value": -80.0},
                  "severity": "warning", "color": "#ef6c00"}]
        self.assertEqual("warning",
            evaluate_entity(state="-80", domain="sensor", rules=rules)["level"])
        self.assertEqual("normal",
            evaluate_entity(state="-79", domain="sensor", rules=rules)["level"])

    def test_non_numeric_state_skips_threshold_rule(self):
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        result = evaluate_entity(state="on", domain="sensor", rules=rules)
        self.assertEqual("normal", result["level"])

    def test_threshold_requires_type_match_too(self):
        rules = [{"condition": {"type": "device_class", "value": "signal_strength"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        miss = evaluate_entity(state="-85", device_class="temperature", rules=rules)
        self.assertEqual("normal", miss["level"])

    def test_range_ordering_first_hit_wins(self):
        rules = [
            {"condition": {"type": "device_class", "value": "signal_strength"},
             "threshold": {"op": "<", "value": -80.0},
             "severity": "critical", "color": "#c62828"},
            {"condition": {"type": "device_class", "value": "signal_strength"},
             "threshold": {"op": "<", "value": -60.0},
             "severity": "warning", "color": "#ef6c00"},
        ]
        self.assertEqual("critical",
            evaluate_entity(state="-85", device_class="signal_strength", rules=rules)["level"])
        self.assertEqual("warning",
            evaluate_entity(state="-70", device_class="signal_strength", rules=rules)["level"])
        self.assertEqual("normal",
            evaluate_entity(state="-50", device_class="signal_strength", rules=rules)["level"])

    def test_offline_beats_threshold(self):
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        result = evaluate_entity(state="unavailable", domain="sensor", rules=rules)
        self.assertEqual("offline", result["level"])

    def test_threshold_operator_gt(self):
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "threshold": {"op": ">", "value": 90.0},
                  "severity": "critical", "color": "#c62828"}]
        self.assertEqual("critical",
            evaluate_entity(state="95", domain="sensor", rules=rules)["level"])
        self.assertEqual("normal",
            evaluate_entity(state="85", domain="sensor", rules=rules)["level"])

    def test_unknown_with_threshold_rule_falls_to_info(self):
        # unknown is non-numeric -> threshold rule skips -> info floor (never benign-critical)
        rules = [{"condition": {"type": "domain", "value": "sensor"},
                  "threshold": {"op": "<", "value": -80.0},
                  "severity": "critical", "color": "#c62828"}]
        result = evaluate_entity(state="unknown", domain="sensor", rules=rules)
        self.assertEqual("info", result["level"])


if __name__ == "__main__":
    unittest.main()