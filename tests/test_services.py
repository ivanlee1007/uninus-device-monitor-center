"""set_display_order + test_alert_rule services and the services.yaml contract.

Docs/02 §8: the arrange-mode order persists in entry options and is written
EXCLUSIVELY through this service — the card never writes backend state.
Docs/03 §3.2: test_alert_rule fires one real ServiceRegistry call.
"""

from __future__ import annotations

import os
import unittest
from datetime import UTC, datetime
from pathlib import Path

from native_base import NativeCase

from custom_components.uninus_device_monitor_center.const import (
    CONF_DISPLAY_ORDER,
    DOMAIN,
    SERVICE_EXPORT_AUDIT,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
)
from custom_components.uninus_device_monitor_center.runtime import CenterRuntime
from custom_components.uninus_device_monitor_center.services import (
    async_register_services,
    ordered_subentry_ids,
)


class SetDisplayOrderServiceTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        async_register_services(self.hass)
        self.entry = self.make_entry()
        self.subentry_ids: list[str] = []
        for index in range(3):
            dev = self.make_device(self.entry, f"dev-{index}")
            ent = self.make_entity(dev, f"e{index}")
            subentry = self.add_subentry(self.entry, self.payload(dev.id, ent.entity_id))
            self.subentry_ids.append(subentry.subentry_id)

    async def call(self, ids, entry_id=None):
        await self.hass.services.async_call(
            DOMAIN,
            SERVICE_SET_DISPLAY_ORDER,
            {"entry_id": entry_id or self.entry.entry_id, "subentry_ids": list(ids)},
            blocking=True,
        )

    async def test_service_persists_order_into_options(self):
        ids = self.subentry_ids
        await self.call([ids[2], ids[0], ids[1]])
        self.assertEqual(
            [ids[2], ids[0], ids[1]], self.entry.options[CONF_DISPLAY_ORDER]
        )

    async def test_unknown_and_duplicate_ids_filtered_missing_appended(self):
        ids = self.subentry_ids
        await self.call([ids[2], "ghost", ids[2]])
        # requested known ids lead (deduplicated); the rest keep stored order
        self.assertEqual(
            [ids[2], ids[0], ids[1]], self.entry.options[CONF_DISPLAY_ORDER]
        )

    async def test_empty_list_persists_empty(self):
        await self.call([])
        self.assertEqual([], self.entry.options[CONF_DISPLAY_ORDER])

    async def test_unknown_entry_is_a_logged_noop(self):
        await self.call(self.subentry_ids, entry_id="no-such-entry")
        self.assertNotIn(CONF_DISPLAY_ORDER, self.entry.options)

    async def test_other_options_keys_survive(self):
        # The service MERGES into entry options — keys written by other
        # surfaces (e.g. the M3 rules tab) must never be dropped.
        entry = self.make_entry(
            "Merge", options={"severity_rules": [], "audit_retention_days": 30}
        )
        ids = []
        for index in range(2):
            dev = self.make_device(entry, f"merge-dev-{index}")
            ent = self.make_entity(dev, f"merge-e{index}")
            subentry = self.add_subentry(entry, self.payload(dev.id, ent.entity_id))
            ids.append(subentry.subentry_id)
        await self.call([ids[1], ids[0]], entry_id=entry.entry_id)
        self.assertEqual(30, entry.options["audit_retention_days"])
        self.assertEqual([ids[1], ids[0]], entry.options[CONF_DISPLAY_ORDER])

    async def test_runtime_caches_order_after_options_update(self):
        ids = self.subentry_ids
        await self.call([ids[1], ids[2], ids[0]])
        runtime = CenterRuntime(self.hass, self.entry)  # rebuild reads options
        self.assertEqual([ids[1], ids[2], ids[0]], runtime.display_order)

    def test_ordered_helper_pure_semantics(self):
        ids = self.subentry_ids
        ordered = ordered_subentry_ids(self.entry, [ids[1], ids[1], "x"])
        self.assertEqual([ids[1], ids[0], ids[2]], ordered)


class TestAlertRuleServiceTests(NativeCase):
    """test_alert_rule: one real ServiceRegistry call, cooldown bypassed."""

    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        async_register_services(self.hass)
        self.entry = self.make_entry()
        self.runtime = CenterRuntime(self.hass, self.entry)
        self.hass.data.setdefault(DOMAIN, {})[self.entry.entry_id] = self.runtime
        from custom_components.uninus_device_monitor_center.alert_dispatch import (
            CenterAlertEngine,
        )

        self.runtime.alert_engine = CenterAlertEngine(self.hass, self.runtime)
        self.calls: list[dict] = []

        async def handler(call):
            self.calls.append(dict(call.data))

        self.hass.services.async_register("demo_alert", "fire", handler)

    async def call_rule(self, rule_id: str, entry_id: str | None = None):
        await self.hass.services.async_call(
            DOMAIN,
            SERVICE_TEST_ALERT_RULE,
            {"entry_id": entry_id or self.entry.entry_id, "rule_id": rule_id},
            blocking=True,
        )

    async def test_unknown_entry_raises(self):
        from homeassistant.exceptions import HomeAssistantError

        with self.assertRaises(HomeAssistantError):
            await self.call_rule("alert-1", entry_id="no-such-entry")

    async def test_unloaded_center_raises(self):
        from homeassistant.exceptions import HomeAssistantError

        unloaded = self.make_entry("Unloaded")
        with self.assertRaises(HomeAssistantError):
            await self.call_rule("alert-1", entry_id=unloaded.entry_id)

    async def test_unknown_rule_raises(self):
        from homeassistant.exceptions import HomeAssistantError

        with self.assertRaises(HomeAssistantError):
            await self.call_rule("nope")

    async def test_valid_rule_fires_bypassing_cooldown(self):
        self.runtime.alert_rules = [
            {
                "id": "alert-1",
                "severity": "offline",
                "service": "demo_alert.fire",
                "target": {},
                "data": {"message": "down"},
                "cooldown_seconds": 600,
                "enabled": True,
            }
        ]
        await self.call_rule("alert-1")
        await self.call_rule("alert-1")  # bypassed → fires again
        self.assertEqual(2, len(self.calls))
        self.assertEqual({"message": "down"}, self.calls[0])


class TestExportAuditServiceTests(NativeCase):
    """export_audit: query the ledger, write canonical CSV, return receipt."""

    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        async_register_services(self.hass)
        self.entry = self.make_entry()
        self.runtime = CenterRuntime(self.hass, self.entry)
        self.hass.data.setdefault(DOMAIN, {})[self.entry.entry_id] = self.runtime
        self.runtime.audit_append({
            "ts": datetime.now(UTC).isoformat(),
            "entity_id": "sensor.a", "device_id": "sub-1",
            "old_value": "", "new_value": "on",
            "severity": "warning", "action": "", "source": "tick",
        })

    async def export(self, **filters):
        return await self.hass.services.async_call(
            DOMAIN,
            SERVICE_EXPORT_AUDIT,
            {"entry_id": self.entry.entry_id, **filters},
            blocking=True,
            return_response=True,
        )

    async def test_export_writes_csv_and_returns_receipt(self):
        from custom_components.uninus_device_monitor_center.audit_store import sha256_text

        response = await self.export()
        self.assertEqual(1, response["record_count"])
        self.assertTrue(os.path.exists(response["path"]))
        with open(response["path"], encoding="utf-8") as handle:
            content = handle.read()
        self.assertEqual(response["sha256"], sha256_text(content))
        self.assertEqual(response["byte_length"], len(content.encode("utf-8")))
        self.assertIn("sensor.a", content)
        self.assertTrue(response["filename"].startswith("audit_"))

    async def test_export_respects_severity_filter(self):
        response = await self.export(severity="critical")
        self.assertEqual(0, response["record_count"])
        response = await self.export(severity="warning")
        self.assertEqual(1, response["record_count"])

    async def test_export_device_filter(self):
        self.assertEqual(0, (await self.export(device_id="other"))["record_count"])
        self.assertEqual(1, (await self.export(device_id="sub-1"))["record_count"])

    async def test_unknown_entry_raises(self):
        from homeassistant.exceptions import HomeAssistantError

        with self.assertRaises(HomeAssistantError):
            await self.hass.services.async_call(
                DOMAIN,
                SERVICE_EXPORT_AUDIT,
                {"entry_id": "no-such-entry"},
                blocking=True,
                return_response=True,
            )


class TestServicesYamlContract(unittest.TestCase):
    """services.yaml must describe exactly the registered services.

    Without the file, Core logs a misleading "Failed to load services.yaml"
    ERROR on every restart's first service-description request (the
    has_services=False branch in helpers/service.py) — v0.5.1 fix.
    """

    def test_services_yaml_covers_registered_services(self):
        import yaml

        path = (
            Path(__file__).resolve().parents[1]
            / "custom_components"
            / "uninus_device_monitor_center"
            / "services.yaml"
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(
            {"set_display_order", "test_alert_rule", "export_audit"}, set(data)
        )
        for name, spec in data.items():
            fields = (spec or {}).get("fields") or {}
            self.assertTrue(fields, f"{name} must describe its fields")

    def test_services_yaml_fields_match_schemas(self):
        import yaml

        from custom_components.uninus_device_monitor_center.services import (
            EXPORT_AUDIT_SCHEMA,
            SERVICE_SCHEMA,
            TEST_ALERT_SCHEMA,
        )

        path = (
            Path(__file__).resolve().parents[1]
            / "custom_components"
            / "uninus_device_monitor_center"
            / "services.yaml"
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))

        def schema_fields(schema):
            return {str(key) for key in schema.schema}

        self.assertEqual(
            schema_fields(SERVICE_SCHEMA),
            set(data["set_display_order"]["fields"]),
        )
        self.assertEqual(
            schema_fields(TEST_ALERT_SCHEMA),
            set(data["test_alert_rule"]["fields"]),
        )
        self.assertEqual(
            schema_fields(EXPORT_AUDIT_SCHEMA),
            set(data["export_audit"]["fields"]),
        )


if __name__ == "__main__":
    unittest.main()