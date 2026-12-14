"""REST form-serialization guard for HA 2026.12 (probatio).

config-flow-authoring rule: every schema field must be a serializable
selector instance — a bare callable validator makes the REST flow view
answer 500 while the module still imports cleanly. Skipped where
probatio is not installed (HA < 2026.12).
"""

from __future__ import annotations

import unittest


class SchemaSerializationTests(unittest.TestCase):
    def test_core_and_label_schemas_serialize(self):
        try:
            import probatio
            from homeassistant.helpers import config_validation as cv
        except ImportError:
            self.skipTest("probatio ships with HA >= 2026.12")
        from custom_components.uninus_device_monitor_center.config_flow import (
            _core_schema,
            _label_schema,
        )

        # Mirror the core REST view (data_entry_flow): selectors serialize
        # through config_validation.custom_serializer.
        custom = getattr(cv, "custom_serializer", None)
        fields = probatio.to_field_list(
            _core_schema({}, "en"), custom_serializer=custom
        )
        self.assertTrue(fields)
        fields = probatio.to_field_list(
            _label_schema({}, "zh"), custom_serializer=custom
        )
        self.assertTrue(fields)


if __name__ == "__main__":
    unittest.main()