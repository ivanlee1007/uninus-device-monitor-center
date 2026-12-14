"""Pure validation contract for device records.

Covers normalization, field-mapped errors, and the stable-id record parse
(docs/01 需求3/5、docs/03 §3.1). No flow or registry involved here.
"""

from __future__ import annotations

import unittest

from custom_components.uninus_device_monitor_center.records import (
    DeviceRecord,
    RecordError,
    clean_text,
    validate_core_payload,
    validate_label_payload,
)

DEV = "0123456789abcdef0123456789ab"  # 32-hex device registry id shape
ULID = "01J5Z8GX7M2Q4R6T8V0W2Y4A6B"  # 26-char Crockford base32 shape


def core(**overrides) -> dict:
    base = {"device_id": DEV, "rep_entity": "sensor.alpha", "rep_mode": "state"}
    base.update(overrides)
    return base


def label(**overrides) -> dict:
    base = {"entity_id": "sensor.beta", "mode": "state"}
    base.update(overrides)
    return base


class CleanTextTests(unittest.TestCase):
    def test_trim_and_non_strings(self):
        self.assertEqual("x", clean_text("  x  "))
        self.assertEqual("", clean_text(None))
        self.assertEqual("", clean_text(5))
        self.assertEqual("", clean_text(""))


class CoreValidationTests(unittest.TestCase):
    def test_valid_payload_is_normalized(self):
        out = validate_core_payload(
            core(name="  Tank A  ", rep_attribute="ignored")
        )
        self.assertEqual("Tank A", out["name"])
        self.assertIsNone(out["rep_attribute"])  # dropped outside attribute mode
        self.assertEqual([], out["labels"])

    def test_blank_name_becomes_none(self):
        self.assertIsNone(validate_core_payload(core(name="   "))["name"])

    def test_attribute_mode_requires_attribute(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(rep_mode="attribute", rep_attribute=" "))
        self.assertEqual("rep_attribute", ctx.exception.field)
        self.assertEqual("attribute_required", ctx.exception.reason)

    def test_attribute_mode_keeps_attribute(self):
        out = validate_core_payload(core(rep_mode="attribute", rep_attribute="unit"))
        self.assertEqual("unit", out["rep_attribute"])

    def test_missing_device(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(device_id="  "))
        self.assertEqual("device_required", ctx.exception.reason)

    def test_invalid_device_id(self):
        for bad in ("dev id!", "dev/id", "x" * 65):
            with self.assertRaises(RecordError) as ctx:
                validate_core_payload(core(device_id=bad))
            self.assertEqual("invalid_device_id", ctx.exception.reason)

    def test_invalid_rep_entity(self):
        for bad in ("", "sensoralpha", "Sensor.Alpha", "sensor.alpha.b"):
            with self.assertRaises(RecordError) as ctx:
                validate_core_payload(core(rep_entity=bad))
            self.assertEqual("rep_entity", ctx.exception.field)
            self.assertEqual("invalid_entity_id", ctx.exception.reason)

    def test_invalid_mode(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(rep_mode="weird"))
        self.assertEqual("invalid_mode", ctx.exception.reason)

    def test_name_too_long(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(name="x" * 121))
        self.assertEqual("name_too_long", ctx.exception.reason)

    def test_unknown_key_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(extra=1))
        self.assertEqual("base", ctx.exception.field)
        self.assertEqual("unexpected_key", ctx.exception.reason)

    def test_non_mapping_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(["not", "a", "mapping"])
        self.assertEqual("invalid_payload", ctx.exception.reason)

    def test_labels_must_be_list(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(labels={"entity_id": "sensor.beta"}))
        self.assertEqual("invalid_labels", ctx.exception.reason)

    def test_duplicate_label_entities_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(labels=[label(), label()]))
        self.assertEqual("duplicate_label_entity", ctx.exception.reason)

    def test_label_validation_errors_surface(self):
        with self.assertRaises(RecordError) as ctx:
            validate_core_payload(core(labels=[{"entity_id": "BAD", "mode": "state"}]))
        self.assertEqual("invalid_entity_id", ctx.exception.reason)


class LabelValidationTests(unittest.TestCase):
    def test_normalization(self):
        out = validate_label_payload(
            label(entity_id=" sensor.beta ", mode=" attribute ", attribute=" unit ")
        )
        self.assertEqual(
            {"entity_id": "sensor.beta", "mode": "attribute", "attribute": "unit",
             "severity": None},
            out,
        )

    def test_attribute_dropped_outside_attribute_mode(self):
        out = validate_label_payload(label(mode="name_only", attribute="leftover"))
        self.assertIsNone(out["attribute"])

    def test_attribute_required(self):
        with self.assertRaises(RecordError) as ctx:
            validate_label_payload(label(mode="attribute"))
        self.assertEqual("attribute", ctx.exception.field)
        self.assertEqual("attribute_required", ctx.exception.reason)

    def test_non_mapping(self):
        with self.assertRaises(RecordError) as ctx:
            validate_label_payload("sensor.beta")
        self.assertEqual("invalid_label", ctx.exception.reason)

    def test_unknown_key(self):
        with self.assertRaises(RecordError) as ctx:
            validate_label_payload(label(bogus=1))
        self.assertEqual("unexpected_key", ctx.exception.reason)

    # -- M3: custom severity (docs/02 §6 沿用型別規則/自訂等級) -------------

    def test_severity_defaults_to_inherit(self):
        self.assertIsNone(validate_label_payload(label())["severity"])
        self.assertIsNone(validate_label_payload(label(severity="   "))["severity"])

    def test_severity_custom_normalized(self):
        out = validate_label_payload(label(severity=" warning "))
        self.assertEqual("warning", out["severity"])

    def test_severity_offline_is_system_owned(self):
        with self.assertRaises(RecordError) as ctx:
            validate_label_payload(label(severity="offline"))
        self.assertEqual("severity", ctx.exception.field)
        self.assertEqual("invalid_severity", ctx.exception.reason)

    def test_severity_unknown_value_rejected(self):
        with self.assertRaises(RecordError) as ctx:
            validate_label_payload(label(severity="apocalypse"))
        self.assertEqual("invalid_severity", ctx.exception.reason)

    def test_stored_payload_without_severity_still_parses(self):
        # M1/M2 stored labels predate the severity key → inherit (None).
        record = DeviceRecord.from_subentry(
            ULID,
            "T",
            validate_core_payload(
                core(labels=[{"entity_id": "sensor.beta", "mode": "state"}])
            ),
        )
        self.assertIsNone(record.labels[0].severity)


class DeviceRecordTests(unittest.TestCase):
    def test_from_subentry_parses_valid_data(self):
        payload = validate_core_payload(
            core(
                name="Tank",
                labels=[label(entity_id="sensor.beta", mode="attribute", attribute="u")],
            )
        )
        record = DeviceRecord.from_subentry(ULID, "Tank", payload)
        self.assertEqual(ULID, record.subentry_id)
        self.assertEqual("Tank", record.title)
        self.assertEqual(DEV, record.device_id)
        self.assertEqual(1, len(record.labels))
        self.assertEqual("sensor.beta", record.labels[0].entity_id)
        self.assertEqual("attribute", record.labels[0].mode)
        self.assertEqual("u", record.labels[0].attribute)

    def test_from_subentry_rejects_malformed(self):
        with self.assertRaises(RecordError):
            DeviceRecord.from_subentry(ULID, "Bad", {"rep_mode": "weird"})

    def test_monitored_entity_ids_dedup_and_order(self):
        payload = validate_core_payload(
            core(
                labels=[
                    label(entity_id="sensor.gamma"),
                    label(entity_id="sensor.alpha"),
                ]
            )
        )
        record = DeviceRecord.from_subentry(ULID, "T", payload)
        self.assertEqual(
            ("sensor.alpha", "sensor.gamma"), record.monitored_entity_ids
        )

    def test_label_as_dict_round_trip(self):
        record = DeviceRecord.from_subentry(
            ULID, "T", validate_core_payload(core(labels=[label()]))
        )
        self.assertEqual(
            {"entity_id": "sensor.beta", "mode": "state", "attribute": None,
             "severity": None},
            record.labels[0].as_dict(),
        )

    def test_label_record_carries_severity(self):
        record = DeviceRecord.from_subentry(
            ULID, "T", validate_core_payload(core(labels=[label(severity="warning")]))
        )
        self.assertEqual("warning", record.labels[0].severity)
        self.assertEqual("warning", record.labels[0].as_dict()["severity"])


if __name__ == "__main__":
    unittest.main()