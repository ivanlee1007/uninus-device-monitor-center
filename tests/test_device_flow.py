"""Device subentry flows against the real ConfigEntries manager.

Covers the M1 acceptance path: add / edit / delete devices through the
native subentry flows, unbounded labels, identity stability, and every
validation branch mapped to a translated error key.
"""

from __future__ import annotations

import unittest
from types import MappingProxyType
from uuid import uuid4

from homeassistant.config_entries import ConfigSubentry
from native_base import NativeCase

from custom_components.uninus_device_monitor_center.const import (
    ACTION_ADD_LABEL,
    ACTION_DELETE_PREFIX,
    ACTION_DONE,
    ACTION_EDIT_PREFIX,
    SUBENTRY_TYPE_DEVICE,
)


def schema_fields(schema) -> set:
    """Extract form field names from a voluptuous schema."""
    return {getattr(key, "schema", key) for key in schema.schema}


def option_values(result) -> list:
    for key, value in result["data_schema"].schema.items():
        if getattr(key, "schema", key) == "label_action":
            return [option["value"] for option in value.config["options"]]
    raise AssertionError("label_action field missing from labels schema")


class DeviceSubentryFlowTests(NativeCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.entry = self.make_entry()
        self.dev_a = self.make_device(self.entry, "dev-a")
        self.dev_b = self.make_device(self.entry, "dev-b")
        self.ent_a1 = self.make_entity(self.dev_a, "a1")
        self.ent_a2 = self.make_entity(self.dev_a, "a2")
        self.ent_b1 = self.make_entity(self.dev_b, "b1")

    # -- helpers -----------------------------------------------------------

    async def start_add_flow(self, device_id, rep_entity, **over):
        flow = self.new_subentry_flow(self.entry)
        payload = {
            "name": "",
            "device_id": device_id,
            "rep_entity": rep_entity,
            "rep_mode": "state",
            "rep_attribute": "",
        }
        payload.update(over)
        return flow, await flow.async_step_user(payload)

    def device_subentries(self):
        return [
            sub
            for sub in self.entry.subentries.values()
            if sub.subentry_type == SUBENTRY_TYPE_DEVICE
        ]

    # -- add path ----------------------------------------------------------

    async def test_add_flow_happy_path_with_labels(self):
        flow = self.new_subentry_flow(self.entry)
        form = await flow.async_step_user(None)
        self.assertEqual("form", form["type"])
        self.assertEqual("user", form["step_id"])
        self.assertEqual(
            {"name", "device_id", "rep_entity", "rep_mode", "rep_attribute",
             "group_id"},
            schema_fields(form["data_schema"]),
        )

        form = await flow.async_step_user(
            {
                "name": "",
                "device_id": self.dev_a.id,
                "rep_entity": self.ent_a1.entity_id,
                "rep_mode": "state",
                "rep_attribute": "",
            }
        )
        self.assertEqual("labels", form["step_id"])
        self.assertEqual([ACTION_ADD_LABEL, ACTION_DONE], option_values(form))

        form = await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
        self.assertEqual("label", form["step_id"])
        form = await flow.async_step_label(
            {
                "label_entity": self.ent_a2.entity_id,
                "label_mode": "attribute",
                "label_attribute": "unit_of_measurement",
            }
        )
        self.assertEqual("labels", form["step_id"])
        self.assertEqual(
            [ACTION_ADD_LABEL, f"{ACTION_EDIT_PREFIX}0", f"{ACTION_DELETE_PREFIX}0", ACTION_DONE],
            option_values(form),
        )

        # Edit label 0: name_only drops the attribute.
        form = await flow.async_step_labels({"label_action": f"{ACTION_EDIT_PREFIX}0"})
        self.assertEqual("label", form["step_id"])
        form = await flow.async_step_label(
            {
                "label_entity": self.ent_a2.entity_id,
                "label_mode": "name_only",
                "label_attribute": "leftover",
            }
        )
        self.assertEqual("labels", form["step_id"])

        result = await flow.async_step_labels({"label_action": ACTION_DONE})
        self.assertEqual("create_entry", result["type"])
        data = result["data"]
        self.assertEqual(1, len(data["labels"]))
        self.assertEqual("name_only", data["labels"][0]["mode"])
        self.assertIsNone(data["labels"][0]["attribute"])

        await self.hass.config_entries.subentries.async_finish_flow(flow, result)
        await self.hass.async_block_till_done()
        subs = self.device_subentries()
        self.assertEqual(1, len(subs))
        sub = subs[0]
        self.assertEqual(26, len(sub.subentry_id))  # ULID identity
        self.assertEqual(self.dev_a.id, sub.data["device_id"])
        self.assertEqual(self.ent_a1.entity_id, sub.data["rep_entity"])

    async def test_title_falls_back_when_name_blank(self):
        flow, result = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        done = await flow.async_step_labels({"label_action": ACTION_DONE})
        await self.hass.config_entries.subentries.async_finish_flow(flow, done)
        sub = self.device_subentries()[0]
        # Version-neutral: the registry may auto-name devices after the entry
        # (2026.12+) or leave them unnamed (2025.12); the fallback chain must
        # resolve through the device name when the display name is blank.
        expected = self.dev_a.name_by_user or self.dev_a.name or "Device"
        self.assertEqual(expected, sub.title)

    async def test_title_uses_display_name(self):
        flow, _ = await self.start_add_flow(
            self.dev_a.id, self.ent_a1.entity_id, name="  水桶 A  "
        )
        done = await flow.async_step_labels({"label_action": ACTION_DONE})
        self.assertEqual("水桶 A", done["title"])

    async def test_unbounded_label_list(self):
        entities = [self.make_entity(self.dev_a, f"x{i}") for i in range(12)]
        flow, _ = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        for entity in entities:
            form = await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
            self.assertEqual("label", form["step_id"])
            form = await flow.async_step_label(
                {"label_entity": entity.entity_id, "label_mode": "state", "label_attribute": ""}
            )
            self.assertEqual("labels", form["step_id"])
        done = await flow.async_step_labels({"label_action": ACTION_DONE})
        self.assertEqual(12, len(done["data"]["labels"]))

    # -- validation branches ----------------------------------------------

    async def test_rep_entity_from_other_device_rejected(self):
        _, result = await self.start_add_flow(self.dev_a.id, self.ent_b1.entity_id)
        self.assertEqual("form", result["type"])
        self.assertEqual({"rep_entity": "entity_not_in_device"}, result["errors"])

    async def test_unknown_entity_rejected(self):
        _, result = await self.start_add_flow(self.dev_a.id, "sensor.ghost")
        self.assertEqual({"rep_entity": "entity_not_found"}, result["errors"])

    async def test_unknown_device_rejected(self):
        _, result = await self.start_add_flow(
            "ffffffffffffffffffffffffffffffff", self.ent_a1.entity_id
        )
        self.assertEqual({"device_id": "device_not_found"}, result["errors"])

    async def test_duplicate_device_rejected(self):
        self.add_subentry(
            self.entry, self.payload(self.dev_b.id, self.ent_b1.entity_id)
        )
        _, result = await self.start_add_flow(self.dev_b.id, self.ent_b1.entity_id)
        self.assertEqual({"device_id": "device_already_monitored"}, result["errors"])

    async def test_attribute_mode_requires_attribute(self):
        _, result = await self.start_add_flow(
            self.dev_a.id, self.ent_a1.entity_id, rep_mode="attribute", rep_attribute=""
        )
        self.assertEqual({"rep_attribute": "attribute_required"}, result["errors"])

    async def test_invalid_mode_rejected(self):
        _, result = await self.start_add_flow(
            self.dev_a.id, self.ent_a1.entity_id, rep_mode="weird"
        )
        self.assertEqual({"rep_mode": "invalid_mode"}, result["errors"])

    async def test_label_entity_from_other_device_rejected(self):
        flow, _ = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
        form = await flow.async_step_label(
            {"label_entity": self.ent_b1.entity_id, "label_mode": "state", "label_attribute": ""}
        )
        self.assertEqual({"label_entity": "entity_not_in_device"}, form["errors"])

    async def test_label_attribute_required_in_attribute_mode(self):
        flow, _ = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
        form = await flow.async_step_label(
            {
                "label_entity": self.ent_a2.entity_id,
                "label_mode": "attribute",
                "label_attribute": " ",
            }
        )
        self.assertEqual({"label_attribute": "attribute_required"}, form["errors"])

    async def test_duplicate_label_entity_rejected(self):
        flow, _ = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
        await flow.async_step_label(
            {"label_entity": self.ent_a2.entity_id, "label_mode": "state", "label_attribute": ""}
        )
        await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
        form = await flow.async_step_label(
            {"label_entity": self.ent_a2.entity_id, "label_mode": "state", "label_attribute": ""}
        )
        self.assertEqual({"label_entity": "duplicate_label_entity"}, form["errors"])

    # -- delete path --------------------------------------------------------

    async def test_delete_label_via_dropdown(self):
        flow, _ = await self.start_add_flow(self.dev_a.id, self.ent_a1.entity_id)
        for entity in (self.ent_a2, self.ent_a1):
            await flow.async_step_labels({"label_action": ACTION_ADD_LABEL})
            await flow.async_step_label(
                {"label_entity": entity.entity_id, "label_mode": "state", "label_attribute": ""}
            )
        form = await flow.async_step_labels({"label_action": f"{ACTION_DELETE_PREFIX}0"})
        values = option_values(form)
        # Deleting re-indexes: exactly one label row remains, at index 0.
        self.assertEqual(
            [ACTION_ADD_LABEL, f"{ACTION_EDIT_PREFIX}0", f"{ACTION_DELETE_PREFIX}0", ACTION_DONE],
            values,
        )
        done = await flow.async_step_labels({"label_action": ACTION_DONE})
        saved = done["data"]["labels"]
        self.assertEqual(1, len(saved))
        self.assertEqual(self.ent_a1.entity_id, saved[0]["entity_id"])

    # -- reconfigure path ----------------------------------------------------

    async def test_reconfigure_preserves_identity(self):
        stored = self.payload(
            self.dev_a.id,
            self.ent_a1.entity_id,
            name="Old",
            labels=[{"entity_id": self.ent_a2.entity_id, "mode": "state", "attribute": None}],
        )
        sub = self.add_subentry(self.entry, stored, title="Old")
        original_id, original_unique = sub.subentry_id, sub.unique_id

        flow = self.new_subentry_flow(
            self.entry, source="reconfigure", subentry_id=sub.subentry_id
        )
        form = await flow.async_step_reconfigure(None)
        self.assertEqual("reconfigure", form["step_id"])

        form = await flow.async_step_reconfigure(
            {
                "name": "New Name",
                "device_id": self.dev_a.id,
                "rep_entity": self.ent_a1.entity_id,
                "rep_mode": "attribute",
                "rep_attribute": "unit_of_measurement",
            }
        )
        self.assertEqual("labels", form["step_id"])
        result = await flow.async_step_labels({"label_action": ACTION_DONE})
        self.assertEqual("abort", result["type"])
        self.assertEqual("reconfigure_successful", result["reason"])

        updated = self.entry.subentries[original_id]
        self.assertEqual(original_unique, updated.unique_id)
        self.assertEqual("New Name", updated.title)
        self.assertEqual("attribute", updated.data["rep_mode"])
        self.assertEqual(1, len(updated.data["labels"]))

    async def test_reconfigure_allows_same_device(self):
        stored = self.payload(self.dev_a.id, self.ent_a1.entity_id)
        sub = self.add_subentry(self.entry, stored)
        self.add_subentry(self.entry, self.payload(self.dev_b.id, self.ent_b1.entity_id))
        flow = self.new_subentry_flow(
            self.entry, source="reconfigure", subentry_id=sub.subentry_id
        )
        form = await flow.async_step_reconfigure(
            {
                "name": "",
                "device_id": self.dev_a.id,  # unchanged: must not hit duplicate guard
                "rep_entity": self.ent_a1.entity_id,
                "rep_mode": "state",
                "rep_attribute": "",
            }
        )
        self.assertEqual("labels", form["step_id"])

    async def test_reconfigure_of_malformed_stored_record_still_opens(self):
        bad = ConfigSubentry(
            data=MappingProxyType({"device_id": self.dev_a.id, "rep_mode": "weird"}),
            subentry_type=SUBENTRY_TYPE_DEVICE,
            title="Bad",
            unique_id=uuid4().hex,
        )
        self.hass.config_entries.async_add_subentry(self.entry, bad)
        flow = self.new_subentry_flow(
            self.entry, source="reconfigure", subentry_id=bad.subentry_id
        )
        form = await flow.async_step_reconfigure(None)
        self.assertEqual("reconfigure", form["step_id"])


class TestGroupOptionList(unittest.TestCase):
    """M6: the group picker's choice list (pure helper)."""

    def test_shapes_and_dangling_stored_value(self):
        from custom_components.uninus_device_monitor_center.config_flow import (
            _group_option_list,
        )

        choices = _group_option_list({"g1": {"name": "A 區"}}, "gone", "不歸屬")
        self.assertEqual("__no_group__", choices[0]["value"])
        self.assertEqual("不歸屬", choices[0]["label"])
        # the dangling stored value is inserted right after the sentinel
        # (the reconfigure form must round-trip it visibly)
        self.assertEqual("gone", choices[1]["value"])
        self.assertIn("已刪除", choices[1]["label"])
        self.assertEqual("g1", choices[2]["value"])
        self.assertEqual("A 區", choices[2]["label"])

    def test_corrupt_groups_yield_sentinel_only(self):
        from custom_components.uninus_device_monitor_center.config_flow import (
            _group_option_list,
        )

        choices = _group_option_list("not-a-dict", None, "No group")
        self.assertEqual([{"value": "__no_group__", "label": "No group"}], choices)


if __name__ == "__main__":
    unittest.main()