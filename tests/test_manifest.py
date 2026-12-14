"""Manifest / packaging contracts (docs/03 §6、HACS gate 準備)."""

from __future__ import annotations

import json
import tomllib
import unittest
from pathlib import Path

from custom_components.uninus_device_monitor_center.const import DOMAIN

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "uninus_device_monitor_center"

ALLOWED_IOT_CLASS = {
    "cloud_polling",
    "cloud_push",
    "local_polling",
    "local_push",
    "assumed_state",
}
ALLOWED_INTEGRATION_TYPE = {"device", "service", "hub"}


class ManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PKG / "manifest.json").read_text(encoding="utf-8"))
        cls.hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        with (ROOT / "pyproject.toml").open("rb") as handle:
            cls.pyproject = tomllib.load(handle)

    def test_key_order_domain_name_then_alphabetical(self):
        keys = list(self.manifest)
        self.assertEqual(["domain", "name"], keys[:2])
        self.assertEqual(sorted(keys[2:]), keys[2:])

    def test_domain_matches_const(self):
        self.assertEqual(DOMAIN, self.manifest["domain"])
        self.assertEqual("uninus_device_monitor_center", DOMAIN)

    def test_version_contract_manifest_equals_pyproject(self):
        self.assertEqual(
            self.pyproject["project"]["version"], self.manifest["version"]
        )

    def test_flow_and_presentation_fields(self):
        self.assertTrue(self.manifest["config_flow"])
        self.assertIn(self.manifest["integration_type"], ALLOWED_INTEGRATION_TYPE)
        self.assertIn(self.manifest["iot_class"], ALLOWED_IOT_CLASS)

    def test_hacs_contract(self):
        self.assertEqual(self.manifest["name"], self.hacs["name"])
        self.assertTrue(self.hacs["render_readme"])
        self.assertTrue(self.hacs["homeassistant"])

    def test_translations_exist_and_parse(self):
        for rel in (
            "strings.json",
            "translations/en.json",
            "translations/zh-Hant.json",
        ):
            json.loads((PKG / rel).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()