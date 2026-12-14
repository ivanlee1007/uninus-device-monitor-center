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

from homeassistant.exceptions import HomeAssistantError
from native_base import NativeCase

from custom_components.uninus_device_monitor_center.const import (
    CONF_ALERT_RULES,
    CONF_DISPLAY_ORDER,
    CONF_GROUPS,
    CONF_SEVERITY_RULES,
    DOMAIN,
    SERVICE_ADD_DEVICE,
    SERVICE_EXPORT_AUDIT,
    SERVICE_REMOVE_DEVICE,
    SERVICE_SAVE_ALERT_RULES,
    SERVICE_SAVE_GROUPS,
    SERVICE_SAVE_SEVERITY_RULES,
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
    SERVICE_UPDATE_DEVICE,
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
            {
                "set_display_order",
                "test_alert_rule",
                "export_audit",
                "add_device",
                "update_device",
                "remove_device",
                "save_severity_rules",
                "save_alert_rules",
                "save_groups",
            },
            set(data),
        )
        for name, spec in data.items():
            fields = (spec or {}).get("fields") or {}
            self.assertTrue(fields, f"{name} must describe its fields")

    def test_services_yaml_fields_match_schemas(self):
        import yaml

        from custom_components.uninus_device_monitor_center.services import (
            ADD_DEVICE_SCHEMA,
            EXPORT_AUDIT_SCHEMA,
            REMOVE_DEVICE_SCHEMA,
            SAVE_GROUPS_SCHEMA,
            SAVE_RULES_SCHEMA,
            SERVICE_SCHEMA,
            TEST_ALERT_SCHEMA,
            UPDATE_DEVICE_SCHEMA,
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
        self.assertEqual(
            schema_fields(ADD_DEVICE_SCHEMA),
            set(data["add_device"]["fields"]),
        )
        self.assertEqual(
            schema_fields(UPDATE_DEVICE_SCHEMA),
            set(data["update_device"]["fields"]),
        )
        self.assertEqual(
            schema_fields(REMOVE_DEVICE_SCHEMA),
            set(data["remove_device"]["fields"]),
        )
        self.assertEqual(
            schema_fields(SAVE_RULES_SCHEMA),
            set(data["save_severity_rules"]["fields"]),
        )
        self.assertEqual(
            schema_fields(SAVE_RULES_SCHEMA),
            set(data["save_alert_rules"]["fields"]),
        )
        self.assertEqual(
            schema_fields(SAVE_GROUPS_SCHEMA),
            set(data["save_groups"]["fields"]),
        )


class DeviceManagementServiceTests(NativeCase):
    """M8: the in-card settings management services (docs/02 §9 surface).

    Every write the front-end settings page performs rides these services,
    so the registry-level invariants of the subentry flow (device exists,
    not already monitored, entities belong to the device) must hold here too.
    """

    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        async_register_services(self.hass)
        self.entry = self.make_entry()
        self.dev = self.make_device(self.entry, "dev-m8")
        self.ent = self.make_entity(self.dev, "e-m8")
        self.ent_b = self.make_entity(self.dev, "e-m8b")
        self.other_dev = self.make_device(self.entry, "dev-m8x")
        self.other_ent = self.make_entity(self.other_dev, "e-m8x")

    async def call(self, service, **data):
        return await self.hass.services.async_call(
            DOMAIN,
            service,
            {"entry_id": self.entry.entry_id, **data},
            blocking=True,
        )

    async def call_with_response(self, service, **data):
        return await self.hass.services.async_call(
            DOMAIN,
            service,
            {"entry_id": self.entry.entry_id, **data},
            blocking=True,
            return_response=True,
        )

    async def test_add_device_creates_subentry(self):
        result = await self.call_with_response(
            SERVICE_ADD_DEVICE,
            name="灌溉區 1",
            device_id=self.dev.id,
            rep_entity=self.ent.entity_id,
            rep_mode="state",
            labels=[{"entity_id": self.ent_b.entity_id, "mode": "state"}],
        )
        subentry_id = result["subentry_id"]
        self.assertIn(subentry_id, self.entry.subentries)
        subentry = self.entry.subentries[subentry_id]
        self.assertEqual("灌溉區 1", subentry.title)
        self.assertEqual(self.dev.id, subentry.data["device_id"])
        self.assertEqual(self.ent.entity_id, subentry.data["rep_entity"])
        self.assertEqual(1, len(subentry.data["labels"]))

    async def test_add_device_rejects_duplicate_device(self):
        await self.call(
            SERVICE_ADD_DEVICE,
            name="A",
            device_id=self.dev.id,
            rep_entity=self.ent.entity_id,
            rep_mode="state",
        )
        with self.assertRaises(HomeAssistantError) as ctx:
            await self.call(
                SERVICE_ADD_DEVICE,
                name="B",
                device_id=self.dev.id,
                rep_entity=self.ent.entity_id,
                rep_mode="state",
            )
        self.assertIn("device_already_monitored", str(ctx.exception))

    async def test_add_device_rejects_unknown_device_and_foreign_entity(self):
        with self.assertRaises(HomeAssistantError) as ctx:
            await self.call(
                SERVICE_ADD_DEVICE,
                name="A",
                device_id="ghost-device",
                rep_entity=self.ent.entity_id,
                rep_mode="state",
            )
        self.assertIn("device_not_found", str(ctx.exception))
        with self.assertRaises(HomeAssistantError) as ctx:
            await self.call(
                SERVICE_ADD_DEVICE,
                name="A",
                device_id=self.dev.id,
                rep_entity=self.other_ent.entity_id,
                rep_mode="state",
            )
        self.assertIn("entity_not_in_device", str(ctx.exception))

    async def test_update_device_edits_in_place(self):
        result = await self.call_with_response(
            SERVICE_ADD_DEVICE,
            name="Old",
            device_id=self.dev.id,
            rep_entity=self.ent.entity_id,
            rep_mode="state",
            group_id="g1",
        )
        subentry_id = result["subentry_id"]
        await self.call(
            SERVICE_UPDATE_DEVICE,
            subentry_id=subentry_id,
            name="New",
            rep_mode="attribute",
            rep_attribute="feels_like",
            group_id="",
        )
        subentry = self.entry.subentries[subentry_id]
        self.assertEqual("New", subentry.title)
        self.assertEqual("attribute", subentry.data["rep_mode"])
        self.assertEqual("feels_like", subentry.data["rep_attribute"])
        # Unassigned groups normalize to group_id=None (validate_core_payload
        # always emits the full canonical key set).
        self.assertIsNone(subentry.data["group_id"])
        # device_id is immutable through the service.
        self.assertEqual(self.dev.id, subentry.data["device_id"])

    async def test_update_and_remove_unknown_subentry_raise(self):
        with self.assertRaises(HomeAssistantError):
            await self.call(SERVICE_UPDATE_DEVICE, subentry_id="ghost", name="X")
        with self.assertRaises(HomeAssistantError):
            await self.call(SERVICE_REMOVE_DEVICE, subentry_id="ghost")

    async def test_remove_device_deletes_subentry(self):
        result = await self.call_with_response(
            SERVICE_ADD_DEVICE,
            name="A",
            device_id=self.dev.id,
            rep_entity=self.ent.entity_id,
            rep_mode="state",
        )
        await self.call(SERVICE_REMOVE_DEVICE, subentry_id=result["subentry_id"])
        self.assertNotIn(result["subentry_id"], self.entry.subentries)

    async def test_save_severity_rules_merges_into_options(self):
        entry = self.make_entry(
            "Rules", options={"audit_retention_days": 30}
        )
        rules = [
            {
                "condition": {"type": "domain", "value": "sensor"},
                "severity": "warning",
                "color": "#ff9800",
            }
        ]
        await self.hass.services.async_call(
            DOMAIN,
            SERVICE_SAVE_SEVERITY_RULES,
            {"entry_id": entry.entry_id, "rules": rules},
            blocking=True,
        )
        self.assertEqual(rules, entry.options[CONF_SEVERITY_RULES])
        self.assertEqual(30, entry.options["audit_retention_days"])
        with self.assertRaises(HomeAssistantError):
            await self.hass.services.async_call(
                DOMAIN,
                SERVICE_SAVE_SEVERITY_RULES,
                {
                    "entry_id": entry.entry_id,
                    "rules": [
                        {
                            "condition": {"type": "domain", "value": "sensor"},
                            "severity": "offline",
                            "color": "#ff9800",
                        }
                    ],
                },
                blocking=True,
            )

    async def test_save_alert_rules_and_groups(self):
        alert = {
            "id": "abc123",
            "severity": "offline",
            "service": "demo_alert.fire",
            "target": {},
            "data": {},
            "cooldown_seconds": 1800,
            "enabled": True,
        }
        await self.call(SERVICE_SAVE_ALERT_RULES, rules=[alert])
        self.assertEqual([alert], self.entry.options[CONF_ALERT_RULES])
        groups = {"g1": {"name": "灌溉系統"}}
        await self.call(SERVICE_SAVE_GROUPS, groups=groups)
        self.assertEqual(groups, self.entry.options[CONF_GROUPS])
        with self.assertRaises(HomeAssistantError):
            await self.call(SERVICE_SAVE_GROUPS, groups={"BAD ID!": {"name": "x"}})


if __name__ == "__main__":
    unittest.main()