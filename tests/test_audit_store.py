"""Audit ledger model + file layer (M6, docs/03 §3.3).

Pure tests: bounded record validation, ring/retention semantics, tolerant
JSONL parsing, canonical CSV/JSONL bytes, and the file layer's durability
contract (readback verification, rollback boundary, corrupt-line tolerance).
"""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import UTC, datetime

from custom_components.uninus_device_monitor_center.audit_store import (
    AuditRing,
    append_audit_line,
    compact_audit_file,
    load_audit_file,
    parse_jsonl,
    render_csv,
    render_jsonl,
    sha256_text,
    validate_audit_record,
)
from custom_components.uninus_device_monitor_center.const import (
    AUDIT_CSV_COLUMNS,
    MAX_AUDIT_RECORDS,
)
from custom_components.uninus_device_monitor_center.records import RecordError

NOW = datetime(2026, 12, 14, 12, 0, 0, tzinfo=UTC)


def record(**overrides):
    base = {
        "ts": "2026-12-14T12:00:00+00:00",
        "entity_id": "sensor.a",
        "device_id": "sub-1",
        "old_value": "on",
        "new_value": "off",
        "severity": "warning",
        "action": "",
        "source": "state_event",
    }
    base.update(overrides)
    return base


class RecordValidationTests(unittest.TestCase):
    def test_valid_record_normalized(self):
        out = validate_audit_record(record(ts="2026-12-14T12:00:00Z"))
        self.assertEqual("2026-12-14T12:00:00+00:00", out["ts"])
        self.assertEqual("sensor.a", out["entity_id"])

    def test_naive_ts_assumed_utc(self):
        out = validate_audit_record(record(ts="2026-12-14T12:00:00"))
        self.assertEqual("2026-12-14T12:00:00+00:00", out["ts"])

    def test_offset_ts_converted_to_utc(self):
        out = validate_audit_record(record(ts="2026-12-14T20:00:00+08:00"))
        self.assertEqual("2026-12-14T12:00:00+00:00", out["ts"])

    def test_invalid_ts_shapes(self):
        for ts in ("", "not-a-time", "2026-13-45T99:99:99Z", 42, None):
            with self.assertRaises(RecordError, msg=repr(ts)) as ctx:
                validate_audit_record(record(ts=ts))
            self.assertEqual("invalid_ts", ctx.exception.reason)

    def test_bounded_fields(self):
        with self.assertRaises(RecordError):
            validate_audit_record(record(entity_id=""))
        with self.assertRaises(RecordError):
            validate_audit_record(record(entity_id="x" * 129))
        with self.assertRaises(RecordError):
            validate_audit_record(record(device_id=""))
        with self.assertRaises(RecordError):
            validate_audit_record(record(old_value="x" * 201))
        with self.assertRaises(RecordError):
            validate_audit_record(record(new_value=42))
        with self.assertRaises(RecordError):
            validate_audit_record(record(action="x" * 201))
        # control characters corrupt the JSONL line structure
        with self.assertRaises(RecordError):
            validate_audit_record(record(old_value="ok\x00bad"))

    def test_severity_and_source_enums(self):
        validate_audit_record(record(severity=""))  # empty allowed (no level yet)
        validate_audit_record(record(severity="offline"))
        with self.assertRaises(RecordError):
            validate_audit_record(record(severity="apocalypse"))
        for source in ("state_event", "tick", "test", "manual"):
            validate_audit_record(record(source=source))
        with self.assertRaises(RecordError):
            validate_audit_record(record(source="bogus"))

    def test_unexpected_key_and_non_mapping(self):
        with self.assertRaises(RecordError) as ctx:
            validate_audit_record(record(extra=1))
        self.assertEqual("unexpected_key", ctx.exception.reason)
        with self.assertRaises(RecordError):
            validate_audit_record(["not", "a", "mapping"])


class RingTests(unittest.TestCase):
    def test_append_trims_to_cap(self):
        ring = AuditRing(max_records=3)
        for i in range(5):
            ring.append(record(entity_id=f"sensor.e{i}"))
        self.assertEqual(3, len(ring))
        self.assertEqual(["sensor.e2", "sensor.e3", "sensor.e4"],
                         [r["entity_id"] for r in ring.records])

    def test_default_cap_is_module_constant(self):
        ring = AuditRing()
        self.assertEqual(MAX_AUDIT_RECORDS, ring.max_records)

    def test_query_and_filters(self):
        ring = AuditRing([
            record(entity_id="sensor.a", severity="warning",
                   ts="2026-12-14T12:00:00+00:00"),
            record(entity_id="sensor.b", severity="critical",
                   ts="2026-12-10T12:00:00+00:00"),
            record(entity_id="sensor.a", severity="warning",
                   ts="2026-11-01T12:00:00+00:00"),
        ])
        self.assertEqual(3, len(ring.query()))
        self.assertEqual(2, len(ring.query(device_id="sub-1", severity="warning")))
        # days window: only the two December rows survive a 10-day window
        rows = ring.query(days=10, now=NOW)
        self.assertEqual(2, len(rows))
        # AND composition: the critical row is inside the 10-day window…
        rows = ring.query(severity="critical", days=10, now=NOW)
        self.assertEqual(1, len(rows))
        # …but outside a 3-day window, so AND excludes it.
        rows = ring.query(severity="critical", days=3, now=NOW)
        self.assertEqual([], rows)

    def test_recent_is_newest_first_and_bounded(self):
        ring = AuditRing([
            record(entity_id="sensor.a", ts="2026-12-14T10:00:00+00:00"),
            record(entity_id="sensor.b", ts="2026-12-14T11:00:00+00:00"),
            record(entity_id="sensor.a", ts="2026-12-14T12:00:00+00:00"),
        ])
        rows = ring.recent("sub-1", 5)
        self.assertEqual(["sensor.a", "sensor.b", "sensor.a"],
                         [r["entity_id"] for r in rows])
        self.assertEqual(2, len(ring.recent("sub-1", 2)))

    def test_compact_drops_retention_and_trims_cap(self):
        ring = AuditRing([
            record(ts="2026-01-01T00:00:00+00:00"),  # older than retention
            record(ts="2026-12-13T00:00:00+00:00"),
            record(ts="2026-12-14T00:00:00+00:00"),
        ], max_records=2)
        kept = ring.compact(retention_days=7, now=NOW)
        self.assertEqual(2, len(kept))  # retention dropped one; cap trims to 2
        self.assertEqual("2026-12-14T00:00:00+00:00", kept[-1]["ts"])


class SerializationTests(unittest.TestCase):
    def test_jsonl_round_trip(self):
        records = [validate_audit_record(record())]
        text = render_jsonl(records)
        parsed, corrupt = parse_jsonl(text)
        self.assertEqual(0, corrupt)
        self.assertEqual(records, parsed)

    def test_jsonl_canonical_bytes(self):
        a = render_jsonl([validate_audit_record(record())])
        b = render_jsonl([validate_audit_record(record())])
        self.assertEqual(a, b)
        self.assertTrue(a.endswith("\n"))
        self.assertEqual("", render_jsonl([]))

    def test_corrupt_lines_skipped_and_counted(self):
        text = (
            render_jsonl([validate_audit_record(record())])
            + "not json\n"
            + '{"ts": "bad"}\n'
            + "\n"  # blank lines ignored, not corrupt
        )
        parsed, corrupt = parse_jsonl(text)
        self.assertEqual(1, len(parsed))
        self.assertEqual(2, corrupt)

    def test_csv_canonical_and_quoting(self):
        records = [validate_audit_record(record(old_value="a,b", new_value='say "hi"'))]
        text = render_csv(records)
        self.assertEqual(text, render_csv(records))  # deterministic
        lines = text.splitlines()
        self.assertEqual(list(AUDIT_CSV_COLUMNS), lines[0].split(","))
        self.assertIn('"a,b"', text)
        self.assertIn('"say ""hi"""', text)

    def test_sha256_stable(self):
        self.assertEqual(sha256_text("x"), sha256_text("x"))
        self.assertNotEqual(sha256_text("x"), sha256_text("y"))


class FileLayerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "audit.jsonl")

    def test_load_missing_file(self):
        ring, corrupt, existed = load_audit_file(self.path)
        self.assertEqual(0, len(ring))
        self.assertEqual(0, corrupt)
        self.assertFalse(existed)

    def test_append_then_load(self):
        append_audit_line(self.path, record())
        append_audit_line(self.path, record(entity_id="sensor.b"))
        ring, corrupt, existed = load_audit_file(self.path)
        self.assertTrue(existed)
        self.assertEqual(0, corrupt)
        self.assertEqual(2, len(ring))

    def test_append_creates_parent_dirs(self):
        nested = os.path.join(self._tmp.name, "sub", "dir", "audit.jsonl")
        append_audit_line(nested, record())
        self.assertTrue(os.path.exists(nested))

    def test_corrupt_lines_tolerated_on_load(self):
        append_audit_line(self.path, record())
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write("garbage line\n")
        ring, corrupt, _ = load_audit_file(self.path)
        self.assertEqual(1, len(ring))
        self.assertEqual(1, corrupt)

    def test_compact_replaces_and_verifies(self):
        append_audit_line(self.path, record())
        kept = [validate_audit_record(record(entity_id="sensor.new"))]
        compact_audit_file(self.path, kept)
        ring, corrupt, _ = load_audit_file(self.path)
        self.assertEqual(0, corrupt)
        self.assertEqual(1, len(ring))
        self.assertEqual("sensor.new", ring.records[0]["entity_id"])
        # no temp files left behind
        self.assertEqual([], [n for n in os.listdir(self._tmp.name)
                              if n.startswith(".audit-")])

    def test_compact_invalid_record_leaves_original_untouched(self):
        append_audit_line(self.path, record())
        before = open(self.path, encoding="utf-8").read()
        with self.assertRaises(RecordError):
            compact_audit_file(self.path, [record(entity_id=""), record()])
        after = open(self.path, encoding="utf-8").read()
        self.assertEqual(before, after)  # rollback boundary
        self.assertEqual([], [n for n in os.listdir(self._tmp.name)
                              if n.startswith(".audit-")])


if __name__ == "__main__":
    unittest.main()