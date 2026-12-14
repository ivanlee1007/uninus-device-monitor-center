"""Flow registration guard (config-flow-authoring: HANDLERS 註冊測試)."""

from __future__ import annotations

import unittest

from homeassistant.config_entries import HANDLERS

import custom_components.uninus_device_monitor_center.config_flow as config_flow
from custom_components.uninus_device_monitor_center.const import (
    DOMAIN,
    SUBENTRY_TYPE_DEVICE,
)


class RegistrationTests(unittest.TestCase):
    def test_domain_is_registered_in_handlers(self):
        self.assertIs(HANDLERS.get(DOMAIN), config_flow.CenterConfigFlow)

    def test_supported_subentry_types(self):
        types = config_flow.CenterConfigFlow.async_get_supported_subentry_types(None)
        self.assertEqual({SUBENTRY_TYPE_DEVICE: config_flow.DeviceSubentryFlow}, types)


if __name__ == "__main__":
    unittest.main()