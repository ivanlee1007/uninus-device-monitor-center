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
    "label": {"label_entity", "label_mode", "label_attribute"},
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
    "invalid_label",
    "invalid_labels",
    "invalid_mode",
    "invalid_payload",
    "name_too_long",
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


def emitted_reasons():
    """Collect every machine reason the code can emit, from source."""
    reasons = set()
    records_src = (PKG / "records.py").read_text(encoding="utf-8")
    reasons |= set(
        re.findall(r'RecordError\(\s*[^,]+,\s*"([a-z_]+)"\s*\)', records_src)
    )
    flow_src = (PKG / "config_flow.py").read_text(encoding="utf-8")
    reasons |= set(re.findall(r'errors\[[^\]]+\]\s*=\s*"([a-z_]+)"', flow_src))
    return reasons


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
        emitted = emitted_reasons()
        self.assertTrue(emitted, "source scan found no error reasons")
        for locale_name, locale in (("en", self.en), ("zh", self.zh)):
            keys = set(locale["config_subentries"]["device"]["error"])
            self.assertEqual(emitted, keys, f"{locale_name} error key drift")
        self.assertEqual(EXPECTED_ERRORS, emitted)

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