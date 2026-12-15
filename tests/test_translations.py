"""Translation key-set and native-page string contracts.

Guards (config-flow-authoring rules):
- subentry ``entry_type`` / ``initiate_flow.*`` must be plain STRINGS
  (the core frontend localizes them as strings; objects render empty);
- every error reason the code can emit exists in BOTH locales;
- every step title / data / data_description the forms emit exists;
- en.json mirrors strings.json.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "uninus_device_monitor_center"

EXPECTED_STEPS = {"user", "reconfigure", "labels", "label"}
STEP_FIELDS = {
    "user": {"name", "device_id", "rep_entity", "rep_mode", "rep_attribute"},
    "reconfigure": {"name", "device_id", "rep_entity", "rep_mode", "rep_attribute"},
    "labels": {"label_action"},
    "label": {"label_entity", "label_mode", "label_attribute", "label_severity"},
}
OPTIONS_STEPS = {
    "init",
    "rules",
    "rule",
    "alerts",
    "alert",
    "groups",
    "group",
    "audit",
    "audit_filter",
    "devices",
    "device_detail",
}
EXPECTED_ERRORS = {
    "attribute_required",
    "device_already_monitored",
    "device_not_found",
    "device_required",
    "duplicate_label_entity",
    "entity_not_found",
    "entity_not_in_device",
    "invalid_device_id",
    "invalid_entity_id",
    "invalid_group_id",
    "invalid_label",
    "invalid_labels",
    "invalid_mode",
    "invalid_payload",
    "invalid_severity",
    "name_too_long",
    "unexpected_key",
}
EXPECTED_OPTIONS_ERRORS = {
    "invalid_alert_rule",
    "invalid_alert_rules",
    "invalid_color",
    "invalid_condition",
    "invalid_condition_type",
    "invalid_condition_value",
    "invalid_cooldown",
    "invalid_data",
    "invalid_groups",
    "invalid_rule",
    "invalid_rules",
    "invalid_severity",
    "invalid_service",
    "invalid_target",
    "invalid_threshold",
    "invalid_threshold_op",
    "invalid_threshold_value",
    "unexpected_key",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dotted_keys(node, prefix=""):
    out = set()
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            out.add(path)
            out |= dotted_keys(value, path)
    return out


def _reason_scan(path: Path) -> set:
    """Collect every machine reason a source file can emit."""
    source = path.read_text(encoding="utf-8")
    reasons = set(re.findall(r'RecordError\(\s*[^,]+,\s*"([a-z_]+)"\s*\)', source))
    reasons |= set(re.findall(r'errors\[[^\]]+\]\s*=\s*"([a-z_]+)"', source))
    return reasons


# config_flow hosts BOTH surfaces (subentry + options). These literals are
# options-surface form pre-checks whose canonical reasons live in the options
# error section — the rule/group models emit the same codes — so they are
# excluded from the subentry comparison and each section matches exactly.
_OPTIONS_ONLY_FLOW_LITERALS = {"invalid_data", "invalid_cooldown", "invalid_groups"}


def subentry_reasons() -> set:
    """Reasons emittable by the subentry/config-flow surfaces."""
    reasons = _reason_scan(PKG / "records.py") | _reason_scan(PKG / "config_flow.py")
    return reasons - _OPTIONS_ONLY_FLOW_LITERALS


def rules_reasons() -> set:
    """Reasons emittable by the rule models (options flow errors)."""
    return (
        _reason_scan(PKG / "severity_rules.py")
        | _reason_scan(PKG / "alert_rules.py")
        | _reason_scan(PKG / "groups.py")
    )


class TranslationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.strings = load(PKG / "strings.json")
        cls.en = load(PKG / "translations" / "en.json")
        cls.zh = load(PKG / "translations" / "zh-Hant.json")

    def test_en_mirrors_strings(self):
        self.assertEqual(self.strings, self.en)

    def test_subentry_key_sets_identical_across_locales(self):
        keys = {
            "strings": dotted_keys(self.strings.get("config_subentries", {})),
            "en": dotted_keys(self.en.get("config_subentries", {})),
            "zh": dotted_keys(self.zh.get("config_subentries", {})),
        }
        self.assertEqual(keys["strings"], keys["en"])
        self.assertEqual(keys["strings"], keys["zh"])

    def test_native_page_string_keys_are_plain_strings(self):
        for locale in (self.en, self.zh):
            device = locale["config_subentries"]["device"]
            self.assertIsInstance(device["entry_type"], str)
            self.assertTrue(device["entry_type"])
            for key in ("user", "reconfigure"):
                value = device["initiate_flow"][key]
                self.assertIsInstance(value, str, f"initiate_flow.{key}")
                self.assertTrue(value)

    def test_every_step_has_title_and_field_copy(self):
        for locale_name, locale in (("en", self.en), ("zh", self.zh)):
            steps = locale["config_subentries"]["device"]["step"]
            self.assertEqual(EXPECTED_STEPS, set(steps))
            for step_id, fields in STEP_FIELDS.items():
                step = steps[step_id]
                self.assertIsInstance(step.get("title"), str)
                self.assertTrue(step["title"])
                self.assertTrue(fields <= set(step.get("data", {})))
                self.assertTrue(fields <= set(step.get("data_description", {})))
                for field in fields:
                    self.assertTrue(step["data"][field], f"{locale_name} {step_id}.{field}")
                    self.assertTrue(
                        step["data_description"][field],
                        f"{locale_name} {step_id}.data_description.{field}",
                    )

    def test_error_keys_match_emitted_reasons_exactly(self):
        emitted = subentry_reasons()
        self.assertTrue(emitted, "source scan found no error reasons")
        for locale_name, locale in (("en", self.en), ("zh", self.zh)):
            keys = set(locale["config_subentries"]["device"]["error"])
            self.assertEqual(emitted, keys, f"{locale_name} error key drift")
        self.assertEqual(EXPECTED_ERRORS, emitted)

    def test_options_error_keys_match_rule_reasons(self):
        emitted = rules_reasons()
        self.assertEqual(EXPECTED_OPTIONS_ERRORS, emitted)
        for locale_name, locale in (("en", self.en), ("zh", self.zh)):
            keys = set(locale["options"]["error"])
            self.assertEqual(emitted, keys, f"{locale_name} options error key drift")

    def test_options_steps_translated(self):
        for locale_name, locale in (("en", self.en), ("zh", self.zh)):
            steps = locale["options"]["step"]
            self.assertEqual(OPTIONS_STEPS, set(steps), locale_name)
            for step_id, step in steps.items():
                self.assertIsInstance(step.get("title"), str, f"{locale_name} {step_id}")
                self.assertTrue(step["title"], f"{locale_name} {step_id}")
                self.assertTrue(step.get("data"), f"{locale_name} {step_id}.data")
            rule_fields = steps["rule"]["data"]
            self.assertEqual(
                {"rule_condition_type", "rule_condition_value", "rule_threshold_op",
                 "rule_threshold_value", "rule_severity", "rule_color"},
                set(rule_fields),
            )
            for field, text in rule_fields.items():
                self.assertTrue(text, f"{locale_name} rule.{field}")

    def test_options_key_sets_identical_across_locales(self):
        keys = {
            "strings": dotted_keys(self.strings.get("options", {})),
            "en": dotted_keys(self.en.get("options", {})),
            "zh": dotted_keys(self.zh.get("options", {})),
        }
        self.assertEqual(keys["strings"], keys["en"])
        self.assertEqual(keys["strings"], keys["zh"])

    def test_services_translated_and_mirrored(self):
        expected_fields = {
            "set_display_order": {"entry_id", "subentry_ids"},
            "test_alert_rule": {"entry_id", "rule_id"},
            "export_audit": {"entry_id", "device_id", "severity", "days"},
            "add_device": {
                "entry_id", "name", "device_id", "rep_entity",
                "rep_mode", "rep_attribute", "labels", "group_id",
            },
            "update_device": {
                "entry_id", "subentry_id", "name", "rep_entity",
                "rep_mode", "rep_attribute", "labels", "group_id",
            },
            "remove_device": {"entry_id", "subentry_id"},
            "save_severity_rules": {"entry_id", "rules"},
            "save_alert_rules": {"entry_id", "rules"},
            "save_groups": {"entry_id", "groups"},
        }
        for locale_name, locale in (
            ("strings", self.strings),
            ("en", self.en),
            ("zh", self.zh),
        ):
            services = locale.get("services", {})
            self.assertEqual(set(expected_fields), set(services), locale_name)
            for service_name, fields in expected_fields.items():
                service = services[service_name]
                self.assertTrue(service.get("name"), f"{locale_name} {service_name}")
                self.assertTrue(
                    service.get("description"), f"{locale_name} {service_name}"
                )
                copied = service.get("fields", {})
                self.assertEqual(fields, set(copied), f"{locale_name} {service_name}")
                for field, copy in copied.items():
                    self.assertTrue(copy.get("name"), f"{locale_name} {service_name}.{field}")
                    self.assertTrue(
                        copy.get("description"), f"{locale_name} {service_name}.{field}"
                    )

    def test_abort_reason_translated(self):
        for locale in (self.en, self.zh):
            abort = locale["config_subentries"]["device"]["abort"]
            self.assertTrue(abort.get("reconfigure_successful"))

    def test_main_flow_step_translated(self):
        for locale in (self.en, self.zh):
            step = locale["config"]["step"]["user"]
            self.assertTrue(step.get("title"))
            self.assertTrue(step["data"].get("name"))
            self.assertTrue(step["data_description"].get("name"))

    def test_summary_sensor_entity_name(self):
        for locale in (self.en, self.zh):
            name = locale["entity"]["sensor"]["summary"]["name"]
            self.assertIsInstance(name, str)
            self.assertTrue(name)


if __name__ == "__main__":
    unittest.main()