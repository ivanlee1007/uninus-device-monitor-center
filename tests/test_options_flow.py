"""Options flow against the real ConfigEntries machinery (docs/02 §9, M3).

Covers: the five-tab menu, planned-tab notices, the severity rules tab
(add/edit/delete/reorder/done), options MERGE persistence (other tabs' keys
survive), validation error mapping, corrupt-stored-rule fallback, and the
label form's severity selector.
"""

from __future__ import annotations

import unittest
from datetime import UTC

from native_base import NativeCase

from custom_components.uninus_device_monitor_center.config_flow import (
    CenterOptionsFlow,
    _label_schema,
)
from custom_components.uninus_device_monitor_center.const import (
    ACTION_ADD_ALERT,
    ACTION_ADD_GROUP,
    ACTION_ADD_RULE,
    ACTION_ALERT_TEST_PREFIX,
    ACTION_ALERT_TOGGLE_PREFIX,
    ACTION_AUDIT_CLEAR,
    ACTION_AUDIT_EXPORT,
    ACTION_AUDIT_FILTER,
    ACTION_DELETE_PREFIX,
    ACTION_DONE,
    ACTION_EDIT_PREFIX,
    ACTION_MOVE_DOWN_PREFIX,
    ACTION_MOVE_UP_PREFIX,
    CONF_ALERT_ACTION,
    CONF_ALERT_AREA_ID,
    CONF_ALERT_COOLDOWN,
    CONF_ALERT_DATA,
    CONF_ALERT_DEVICE_ID,
    CONF_ALERT_ENABLED,
    CONF_ALERT_ENTITY_ID,
    CONF_ALERT_LABEL_ID,
    CONF_ALERT_RULES,
    CONF_ALERT_SERVICE,
    CONF_ALERT_SEVERITY,
    CONF_AUDIT_ACTION,
    CONF_AUDIT_DAYS,
    CONF_AUDIT_DEVICE,
    CONF_AUDIT_RETENTION,
    CONF_AUDIT_RETENTION_DAYS,
    CONF_AUDIT_SEVERITY,
    CONF_DEVICE_ACTION,
    CONF_GROUP_ACTION,
    CONF_GROUP_NAME,
    CONF_GROUPS,
    CONF_LABEL_SEVERITY,
    CONF_OPTIONS_TAB,
    CONF_RULE_ACTION,
    CONF_RULE_COLOR,
    CONF_RULE_CONDITION_TYPE,
    CONF_RULE_CONDITION_VALUE,
    CONF_RULE_SEVERITY,
    CONF_RULE_THRESHOLD_OP,
    CONF_RULE_THRESHOLD_VALUE,
    CONF_SEVERITY_RULES,
    DOMAIN,
    OPTIONS_TAB_ALERTS,
    OPTIONS_TAB_AUDIT,
    OPTIONS_TAB_DEVICES,
    OPTIONS_TAB_GROUPS,
    OPTIONS_TAB_SEVERITY,
)


def fields_of(schema) -> set:
    return {getattr(key, "schema", key) for key in schema.schema}


def select_of(result, field: str):
    for key, value in result["data_schema"].schema.items():
        if getattr(key, "schema", key) == field:
            return value
    raise AssertionError(f"{field} missing from schema")


def options_of(result, field: str) -> list[dict]:
    return select_of(result, field).config["options"]


def rule(cond_type="domain", value="sensor", severity="warning", color="#ef6c00"):
    return {
        "condition": {"type": cond_type, "value": value},
        "severity": severity,
        "color": color,
    }


def stored_alert_rule(**overrides):
    base = {
        "id": "alert-1",
        "severity": "offline",
        "service": "demo_alert.fire",
        "target": {},
        "data": {},
        "cooldown_seconds": 1800,
        "enabled": True,
    }
    base.update(overrides)
    return base


class CenterOptionsFlowTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.entry = self.make_entry()

    def new_flow(self, entry=None) -> CenterOptionsFlow:
        flow = CenterOptionsFlow()
        flow.hass = self.hass
        flow.handler = (entry or self.entry).entry_id
        flow.context = {"source": "user"}
        return flow

    async def to_menu(self, flow) -> dict:
        return await flow.async_step_init(None)

    async def open_rules(self, flow) -> dict:
        return await flow.async_step_rules(None)

    # -- menu ----------------------------------------------------------------

    async def test_menu_lists_five_tabs(self):
        form = await self.to_menu(self.new_flow())
        self.assertEqual("form", form["type"])
        self.assertEqual("init", form["step_id"])
        values = [option["value"] for option in options_of(form, CONF_OPTIONS_TAB)]
        self.assertEqual(
            [OPTIONS_TAB_DEVICES, OPTIONS_TAB_SEVERITY, OPTIONS_TAB_ALERTS,
             OPTIONS_TAB_GROUPS, OPTIONS_TAB_AUDIT],
            values,
        )

    async def test_devices_tab_lists_subentries_with_detail(self):
        self.hass.config.language = "zh-TW"
        entry = self.make_entry(
            "Devices", options={CONF_GROUPS: {"g1": {"name": "灌溉系統"}}}
        )
        dev = self.make_device(entry, "dev-d1")
        ent = self.make_entity(dev, "e-d1")
        payload = self.payload(
            dev.id,
            ent.entity_id,
            labels=[{"entity_id": "input_number.zone1_time", "mode": "state"}],
        )
        payload["group_id"] = "g1"
        self.add_subentry(entry, payload, title="灌溉區 1")
        flow = self.new_flow(entry)
        step = await flow.async_step_init({CONF_OPTIONS_TAB: OPTIONS_TAB_DEVICES})
        self.assertEqual("devices", step["step_id"])
        options = options_of(step, CONF_DEVICE_ACTION)
        # First row: management guidance; second row: the device summary.
        self.assertIn("整合頁面", options[0]["label"])
        self.assertIn("灌溉區 1", options[1]["label"])
        self.assertIn("灌溉系統", options[1]["label"])
        self.assertIn(ent.entity_id, options[1]["label"])
        self.assertIn("1 子標籤", options[1]["label"])
        # Selecting the device opens the read-only detail.
        detail = await flow.async_step_devices(
            {CONF_DEVICE_ACTION: options[1]["value"]}
        )
        self.assertEqual("device_detail", detail["step_id"])
        rows = [o["label"] for o in options_of(detail, CONF_DEVICE_ACTION)]
        self.assertTrue(any("input_number.zone1_time" in row for row in rows), rows)
        self.assertTrue(any("沿用型別規則" in row for row in rows), rows)
        # Any choice returns to the list; done returns to the menu.
        detail_options = options_of(detail, CONF_DEVICE_ACTION)
        back = await flow.async_step_device_detail(
            {CONF_DEVICE_ACTION: detail_options[-1]["value"]}
        )
        self.assertEqual("devices", back["step_id"])
        menu = await flow.async_step_devices({CONF_DEVICE_ACTION: ACTION_DONE})
        self.assertEqual("init", menu["step_id"])
        # Read-only: the tab never writes options.
        self.assertNotIn(CONF_SEVERITY_RULES, entry.options)

    async def test_devices_tab_empty_shows_guidance(self):
        self.hass.config.language = "zh-TW"
        flow = self.new_flow()  # entry without subentries
        step = await flow.async_step_init({CONF_OPTIONS_TAB: OPTIONS_TAB_DEVICES})
        self.assertEqual("devices", step["step_id"])
        options = options_of(step, CONF_DEVICE_ACTION)
        self.assertEqual(1, len(options))
        self.assertIn("尚無監視裝置", options[0]["label"])

    # -- severity rules tab ----------------------------------------------------

    async def test_add_rule_and_done_merges_options(self):
        # entry options are a mappingproxy: seed via make_entry, never mutate.
        entry = self.make_entry("Merge", options={"audit_retention_days": 30})
        flow = self.new_flow(entry)
        rules = await self.open_rules(flow)
        values = [option["value"] for option in options_of(rules, CONF_RULE_ACTION)]
        self.assertEqual([ACTION_ADD_RULE, ACTION_DONE], values)

        form = await flow.async_step_rules({CONF_RULE_ACTION: ACTION_ADD_RULE})
        self.assertEqual("rule", form["step_id"])
        self.assertEqual(
            {CONF_RULE_CONDITION_TYPE, CONF_RULE_CONDITION_VALUE,
             CONF_RULE_THRESHOLD_OP, CONF_RULE_THRESHOLD_VALUE,
             CONF_RULE_SEVERITY, CONF_RULE_COLOR},
            fields_of(form["data_schema"]),
        )

        saved = await flow.async_step_rule(
            {
                CONF_RULE_CONDITION_TYPE: "domain",
                CONF_RULE_CONDITION_VALUE: " SENSOR ",
                CONF_RULE_SEVERITY: "warning",
                CONF_RULE_COLOR: "#EF6C00",
            }
        )
        self.assertEqual("rules", saved["step_id"])
        rows = [option["label"] for option in options_of(saved, CONF_RULE_ACTION)]
        self.assertTrue(any("domain:sensor → warning #ef6c00" in row for row in rows), rows)

        result = await flow.async_step_rules({CONF_RULE_ACTION: ACTION_DONE})
        self.assertEqual("create_entry", result["type"])
        data = result["data"]
        self.assertEqual(30, data["audit_retention_days"])  # merge, not replace
        self.assertEqual(
            [rule(value="sensor")], data[CONF_SEVERITY_RULES]  # normalized
        )

    async def test_invalid_rule_reports_field_error_and_keeps_list(self):
        flow = self.new_flow()
        form = await flow.async_step_rule(
            {
                CONF_RULE_CONDITION_TYPE: "domain",
                CONF_RULE_CONDITION_VALUE: "sensor",
                CONF_RULE_SEVERITY: "warning",
                CONF_RULE_COLOR: "red",
            }
        )
        self.assertEqual("rule", form["step_id"])
        self.assertEqual({CONF_RULE_COLOR: "invalid_color"}, form["errors"])
        rules = await self.open_rules(flow)
        values = [option["value"] for option in options_of(rules, CONF_RULE_ACTION)]
        self.assertEqual([ACTION_ADD_RULE, ACTION_DONE], values)

    async def test_edit_prefills_and_replaces(self):
        entry = self.make_entry(
            "Edit", options={CONF_SEVERITY_RULES: [rule(value="switch", severity="critical")]}
        )
        flow = self.new_flow(entry)
        edit = await flow.async_step_rules(
            {CONF_RULE_ACTION: f"{ACTION_EDIT_PREFIX}0"}
        )
        self.assertEqual("rule", edit["step_id"])
        value_key = next(
            key for key in edit["data_schema"].schema
            if getattr(key, "schema", key) == CONF_RULE_CONDITION_VALUE
        )
        self.assertEqual("switch", value_key.description["suggested_value"])
        saved = await flow.async_step_rule(
            {
                CONF_RULE_CONDITION_TYPE: "domain",
                CONF_RULE_CONDITION_VALUE: "binary_sensor",
                CONF_RULE_SEVERITY: "info",
                CONF_RULE_COLOR: "#0288d1",
            }
        )
        rows = [option["label"] for option in options_of(saved, CONF_RULE_ACTION)]
        self.assertTrue(
            any("domain:binary_sensor → info #0288d1" in row for row in rows), rows
        )
        self.assertFalse(any("switch" in row for row in rows), rows)

    async def test_delete_and_reorder(self):
        entry = self.make_entry(
            "Order",
            options={
                CONF_SEVERITY_RULES: [
                    rule(value="switch", severity="critical", color="#c62828"),
                    rule(value="sensor", severity="warning"),
                ]
            },
        )
        flow = self.new_flow(entry)
        # move rule 2 up → sensor first
        moved = await flow.async_step_rules(
            {CONF_RULE_ACTION: f"{ACTION_MOVE_UP_PREFIX}1"}
        )
        rows = [option["label"] for option in options_of(moved, CONF_RULE_ACTION)]
        self.assertTrue(rows[1].startswith("✎ #1 domain:sensor"), rows)
        # delete index 0 (sensor) → only switch remains
        deleted = await flow.async_step_rules(
            {CONF_RULE_ACTION: f"{ACTION_DELETE_PREFIX}0"}
        )
        rows = [option["label"] for option in options_of(deleted, CONF_RULE_ACTION)]
        self.assertEqual(1, len([row for row in rows if row.startswith("✎")]))
        self.assertTrue(any("domain:switch" in row for row in rows), rows)
        # move down beyond the end is a no-op
        noop = await flow.async_step_rules(
            {CONF_RULE_ACTION: f"{ACTION_MOVE_DOWN_PREFIX}0"}
        )
        rows = [option["label"] for option in options_of(noop, CONF_RULE_ACTION)]
        self.assertTrue(any("domain:switch" in row for row in rows), rows)

    async def test_corrupt_stored_rules_fall_back_to_empty(self):
        entry = self.make_entry(
            "Corrupt", options={CONF_SEVERITY_RULES: [{"condition": {"type": "bogus"}}]}
        )
        flow = self.new_flow(entry)
        rules = await self.open_rules(flow)  # must not raise
        values = [option["value"] for option in options_of(rules, CONF_RULE_ACTION)]
        self.assertEqual([ACTION_ADD_RULE, ACTION_DONE], values)

    # -- label severity selector (subentry flow form) ---------------------------

    def test_label_form_has_severity_selector(self):
        schema = _label_schema({}, "zh")
        self.assertIn(CONF_LABEL_SEVERITY, fields_of(schema))
        options = [option["value"] for option in select_of(
            {"data_schema": schema}, CONF_LABEL_SEVERITY
        ).config["options"]]
        self.assertEqual(["", "normal", "info", "warning", "critical"], options)


    # -- M5: alert tab (docs/02 §9.3) ------------------------------------------

    async def open_alerts(self, flow) -> dict:
        return await flow.async_step_alerts(None)

    async def test_alerts_tab_lists_add_and_done_merges(self):
        entry = self.make_entry("Alerts", options={"audit_retention_days": 30})
        flow = self.new_flow(entry)
        alerts = await self.open_alerts(flow)
        self.assertEqual("alerts", alerts["step_id"])
        values = [option["value"] for option in options_of(alerts, CONF_ALERT_ACTION)]
        self.assertEqual([ACTION_ADD_ALERT, ACTION_DONE], values)
        form = await flow.async_step_alerts({CONF_ALERT_ACTION: ACTION_ADD_ALERT})
        self.assertEqual("alert", form["step_id"])
        self.assertEqual(
            {CONF_ALERT_SEVERITY, CONF_ALERT_SERVICE, CONF_ALERT_ENTITY_ID,
             CONF_ALERT_DEVICE_ID, CONF_ALERT_AREA_ID, CONF_ALERT_LABEL_ID,
             CONF_ALERT_DATA, CONF_ALERT_COOLDOWN, CONF_ALERT_ENABLED},
            fields_of(form["data_schema"]),
        )
        saved = await flow.async_step_alert(
            {
                CONF_ALERT_SEVERITY: "offline",
                CONF_ALERT_SERVICE: "demo_alert.fire",
                CONF_ALERT_DATA: '{"message": "down"}',
                CONF_ALERT_COOLDOWN: 1800,
                CONF_ALERT_ENABLED: True,
            }
        )
        self.assertEqual("alerts", saved["step_id"])
        rows = [option["label"] for option in options_of(saved, CONF_ALERT_ACTION)]
        self.assertTrue(any("demo_alert.fire" in row and "🔔" in row for row in rows), rows)
        result = await flow.async_step_alerts({CONF_ALERT_ACTION: ACTION_DONE})
        self.assertEqual("create_entry", result["type"])
        self.assertEqual(30, result["data"]["audit_retention_days"])  # merge
        stored = result["data"][CONF_ALERT_RULES]
        self.assertEqual(1, len(stored))
        self.assertEqual("offline", stored[0]["severity"])
        self.assertEqual({"message": "down"}, stored[0]["data"])
        self.assertTrue(stored[0]["id"])  # stable id generated

    async def test_alert_invalid_data_json_reports_error(self):
        flow = self.new_flow()
        form = await flow.async_step_alert(
            {
                CONF_ALERT_SEVERITY: "warning",
                CONF_ALERT_SERVICE: "demo_alert.fire",
                CONF_ALERT_DATA: "not json",
                CONF_ALERT_COOLDOWN: 60,
                CONF_ALERT_ENABLED: True,
            }
        )
        self.assertEqual("alert", form["step_id"])
        self.assertEqual({CONF_ALERT_DATA: "invalid_data"}, form["errors"])

    async def test_alert_toggle_and_delete(self):
        entry = self.make_entry(
            "Toggle", options={CONF_ALERT_RULES: [stored_alert_rule()]}
        )
        flow = self.new_flow(entry)
        toggled = await flow.async_step_alerts(
            {CONF_ALERT_ACTION: f"{ACTION_ALERT_TOGGLE_PREFIX}0"}
        )
        rows = [option["label"] for option in options_of(toggled, CONF_ALERT_ACTION)]
        self.assertTrue(any("🔕" in row for row in rows), rows)
        deleted = await flow.async_step_alerts(
            {CONF_ALERT_ACTION: f"{ACTION_DELETE_PREFIX}0"}
        )
        values = [option["value"] for option in options_of(deleted, CONF_ALERT_ACTION)]
        self.assertEqual([ACTION_ADD_ALERT, ACTION_DONE], values)

    async def test_alert_test_action_without_engine_is_a_logged_noop(self):
        entry = self.make_entry(
            "NoEngine", options={CONF_ALERT_RULES: [stored_alert_rule()]}
        )
        flow = self.new_flow(entry)
        # no CenterRuntime/alert_engine in hass.data → logged, no crash
        result = await flow.async_step_alerts(
            {CONF_ALERT_ACTION: f"{ACTION_ALERT_TEST_PREFIX}0"}
        )
        self.assertEqual("alerts", result["step_id"])

    async def test_corrupt_alert_rules_fall_back_to_empty(self):
        entry = self.make_entry(
            "CorruptAlerts", options={CONF_ALERT_RULES: [{"id": "bad"}]}
        )
        flow = self.new_flow(entry)
        alerts = await self.open_alerts(flow)  # must not raise
        values = [option["value"] for option in options_of(alerts, CONF_ALERT_ACTION)]
        self.assertEqual([ACTION_ADD_ALERT, ACTION_DONE], values)


    # -- M6: groups tab (docs/02 §9.3 p4) ---------------------------------------

    async def open_groups(self, flow) -> dict:
        return await flow.async_step_groups(None)

    async def test_groups_tab_add_rename_delete_done(self):
        self.hass.config.language = "zh-TW"
        entry = self.make_entry("Groups", options={"audit_retention_days": 30})
        flow = self.new_flow(entry)
        groups = await self.open_groups(flow)
        self.assertEqual("groups", groups["step_id"])
        values = [option["value"] for option in options_of(groups, CONF_GROUP_ACTION)]
        self.assertEqual([ACTION_ADD_GROUP, ACTION_DONE], values)
        # add
        form = await flow.async_step_groups({CONF_GROUP_ACTION: ACTION_ADD_GROUP})
        self.assertEqual("group", form["step_id"])
        saved = await flow.async_step_group({CONF_GROUP_NAME: "A 區"})
        self.assertEqual("groups", saved["step_id"])
        rows = [option["label"] for option in options_of(saved, CONF_GROUP_ACTION)]
        self.assertTrue(any("A 區" in row and "0 成員" in row for row in rows), rows)
        # rename via edit:0 — the id stays stable
        await flow.async_step_groups({CONF_GROUP_ACTION: f"{ACTION_EDIT_PREFIX}0"})
        saved2 = await flow.async_step_group({CONF_GROUP_NAME: "A 區改名"})
        rows2 = [option["label"] for option in options_of(saved2, CONF_GROUP_ACTION)]
        self.assertTrue(any("A 區改名" in row for row in rows2), rows2)
        # done persists (merge semantics)
        result = await flow.async_step_groups({CONF_GROUP_ACTION: ACTION_DONE})
        self.assertEqual("create_entry", result["type"])
        self.assertEqual(30, result["data"]["audit_retention_days"])
        stored = result["data"][CONF_GROUPS]
        self.assertEqual(1, len(stored))
        group_id = next(iter(stored))
        self.assertEqual("A 區改名", stored[group_id]["name"])
        # delete empties the list again
        entry2 = self.make_entry(
            "Groups2", options={CONF_GROUPS: {group_id: {"name": "A 區改名"}}}
        )
        flow2 = self.new_flow(entry2)
        deleted = await flow2.async_step_groups({CONF_GROUP_ACTION: f"{ACTION_DELETE_PREFIX}0"})
        values2 = [option["value"] for option in options_of(deleted, CONF_GROUP_ACTION)]
        self.assertEqual([ACTION_ADD_GROUP, ACTION_DONE], values2)

    async def test_group_member_count_from_subentries(self):
        self.hass.config.language = "zh-TW"
        entry = self.make_entry("Members", options={CONF_GROUPS: {"g1": {"name": "G1"}}})
        dev = self.make_device(entry, "dev-m")
        ent = self.make_entity(dev, "e-m")
        payload = self.payload(dev.id, ent.entity_id)
        payload["group_id"] = "g1"
        self.add_subentry(entry, payload)
        flow = self.new_flow(entry)
        groups = await self.open_groups(flow)
        rows = [option["label"] for option in options_of(groups, CONF_GROUP_ACTION)]
        self.assertTrue(any("1 成員" in row for row in rows), rows)

    async def test_corrupt_groups_fall_back_to_empty(self):
        entry = self.make_entry(
            "CorruptG", options={CONF_GROUPS: {"Bad Id": {"name": "x"}}}
        )
        flow = self.new_flow(entry)
        groups = await self.open_groups(flow)  # must not raise
        values = [option["value"] for option in options_of(groups, CONF_GROUP_ACTION)]
        self.assertEqual([ACTION_ADD_GROUP, ACTION_DONE], values)

    async def test_group_name_validation(self):
        flow = self.new_flow()
        await flow.async_step_groups({CONF_GROUP_ACTION: ACTION_ADD_GROUP})
        form = await flow.async_step_group({CONF_GROUP_NAME: "   "})
        self.assertEqual("group", form["step_id"])
        self.assertEqual({CONF_GROUP_NAME: "invalid_groups"}, form["errors"])

    # -- M6: audit tab (docs/02 §9.3 p5) ----------------------------------------

    async def open_audit(self, flow) -> dict:
        return await flow.async_step_audit(None)

    async def make_audit_runtime(self, entry, rows: int = 1):
        """Wire a real runtime + ledger + registered export service."""
        from datetime import datetime

        from custom_components.uninus_device_monitor_center.runtime import (
            CenterRuntime,
        )
        from custom_components.uninus_device_monitor_center.services import (
            async_register_services,
        )

        async_register_services(self.hass)
        runtime = CenterRuntime(self.hass, entry)
        self.hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
        dev = self.make_device(entry, f"dev-a-{entry.entry_id}")
        ent = self.make_entity(dev, f"e-a-{entry.entry_id}")
        for index in range(rows):
            runtime.audit_append({
                "ts": datetime.now(UTC).isoformat(),
                "entity_id": ent.entity_id,
                "device_id": "sub-x",
                "old_value": "", "new_value": f"v{index}",
                "severity": "warning", "action": "", "source": "tick",
            })
        return runtime

    async def test_audit_tab_lists_rows_and_exports(self):
        import os

        self.hass.config.language = "zh-TW"
        entry = self.make_entry("Audit")
        await self.make_audit_runtime(entry, rows=2)
        flow = self.new_flow(entry)
        audit = await self.open_audit(flow)
        self.assertEqual("audit", audit["step_id"])
        values = [option["value"] for option in options_of(audit, CONF_AUDIT_ACTION)]
        self.assertIn(ACTION_AUDIT_FILTER, values)
        self.assertIn(ACTION_AUDIT_EXPORT, values)
        self.assertIn(ACTION_DONE, values)
        self.assertEqual(2, len([v for v in values if v.startswith("row:")]))
        # export runs through the REAL service and reports on the list
        exported = await flow.async_step_audit({CONF_AUDIT_ACTION: ACTION_AUDIT_EXPORT})
        labels = [option["label"] for option in options_of(exported, CONF_AUDIT_ACTION)]
        self.assertTrue(any("已匯出 2 筆" in label for label in labels), labels)
        exports = os.path.join(self.hass.config.path(DOMAIN, "exports"))
        self.assertTrue(os.path.isdir(exports) and os.listdir(exports))

    async def test_audit_filter_and_clear(self):
        self.hass.config.language = "zh-TW"
        entry = self.make_entry("AuditF")
        await self.make_audit_runtime(entry, rows=1)
        flow = self.new_flow(entry)
        filt = await flow.async_step_audit({CONF_AUDIT_ACTION: ACTION_AUDIT_FILTER})
        self.assertEqual("audit_filter", filt["step_id"])
        # severity filter with no match → empty-rows message + clear action
        back = await flow.async_step_audit_filter({
            CONF_AUDIT_DEVICE: "__all__",
            CONF_AUDIT_SEVERITY: "critical",
            CONF_AUDIT_DAYS: 3650,
            CONF_AUDIT_RETENTION: 90,
        })
        labels = [option["label"] for option in options_of(back, CONF_AUDIT_ACTION)]
        values = [option["value"] for option in options_of(back, CONF_AUDIT_ACTION)]
        self.assertTrue(any("無稽核記錄" in label for label in labels), labels)
        self.assertIn(ACTION_AUDIT_CLEAR, values)
        cleared = await flow.async_step_audit({CONF_AUDIT_ACTION: ACTION_AUDIT_CLEAR})
        values2 = [option["value"] for option in options_of(cleared, CONF_AUDIT_ACTION)]
        self.assertNotIn(ACTION_AUDIT_CLEAR, values2)
        self.assertIn("row:0", values2)

    async def test_audit_retention_saved_on_done(self):
        entry = self.make_entry("AuditR")
        await self.make_audit_runtime(entry, rows=0)
        flow = self.new_flow(entry)
        await flow.async_step_audit({CONF_AUDIT_ACTION: ACTION_AUDIT_FILTER})
        await flow.async_step_audit_filter({
            CONF_AUDIT_DEVICE: "__all__",
            CONF_AUDIT_SEVERITY: "__all__",
            CONF_AUDIT_DAYS: 3650,
            CONF_AUDIT_RETENTION: 45,
        })
        result = await flow.async_step_audit({CONF_AUDIT_ACTION: ACTION_DONE})
        self.assertEqual("create_entry", result["type"])
        self.assertEqual(45, result["data"][CONF_AUDIT_RETENTION_DAYS])

    async def test_audit_without_runtime_shows_empty(self):
        self.hass.config.language = "zh-TW"
        entry = self.make_entry("AuditNR")  # no runtime in hass.data
        flow = self.new_flow(entry)
        audit = await self.open_audit(flow)
        labels = [option["label"] for option in options_of(audit, CONF_AUDIT_ACTION)]
        self.assertTrue(any("無稽核記錄" in label for label in labels), labels)


if __name__ == "__main__":
    unittest.main()