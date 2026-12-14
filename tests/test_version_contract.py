"""Version contract: manifest == pyproject == const.CARD_VERSION == card JS.

Three-way sync per docs/03 §6: the integration manifest, the pyproject
version, the Python-side CARD_VERSION constant, and the ``CARD_VERSION``
constant embedded in the companion card JS must all carry the same value,
so a Marketplace release can never ship a mismatched card.
"""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = (
    REPO_ROOT / "custom_components" / "uninus_device_monitor_center" / "manifest.json"
)
CARD_JS_PATH = (
    REPO_ROOT
    / "custom_components"
    / "uninus_device_monitor_center"
    / "www"
    / "uninus-device-monitor-center-card.js"
)


class VersionContractTests(unittest.TestCase):
    def test_manifest_matches_pyproject(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], pyproject["project"]["version"])

    def test_const_and_card_js_match_manifest(self):
        from custom_components.uninus_device_monitor_center.const import CARD_VERSION

        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], CARD_VERSION)

        self.assertTrue(CARD_JS_PATH.is_file(), "companion card JS must exist")
        source = CARD_JS_PATH.read_text(encoding="utf-8")
        match = re.search(r'const CARD_VERSION = "([^"]+)"', source)
        self.assertIsNotNone(match, "card JS must define const CARD_VERSION")
        self.assertEqual(manifest["version"], match.group(1))


if __name__ == "__main__":
    unittest.main()