"""Audit ledger: append-only JSONL ring buffer (M6, docs/03 §3.3).

Pure model — no HA imports. The HA side calls the thin synchronous file
functions below via ``async_add_executor_job``. Durability follows the
lineage repo's GuardedStore lessons: readback verification after every
write, a rollback boundary (the original file stays intact until the
compacted temp file is fully written AND verified), and corrupt lines are
skipped-and-counted on load instead of being fatal. Ring cap trims to the
newest records; retention cleanup drops records older than the configured
``audit_retention_days``.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from .const import (
    AUDIT_ACTION_KEY,
    AUDIT_CSV_COLUMNS,
    AUDIT_DEVICE_KEY,
    AUDIT_ENTITY_KEY,
    AUDIT_NEW_KEY,
    AUDIT_OLD_KEY,
    AUDIT_SEVERITY_KEY,
    AUDIT_SOURCE_KEY,
    AUDIT_SOURCES,
    AUDIT_TS_KEY,
    MAX_AUDIT_ACTION_CHARS,
    MAX_AUDIT_ENTITY_CHARS,
    MAX_AUDIT_EXPORT_RECORDS,
    MAX_AUDIT_RECORDS,
    MAX_AUDIT_VALUE_CHARS,
    SEVERITY_LEVELS,
)
from .records import RecordError

_TS_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?\Z"
)
_RECORD_KEYS = frozenset(
    {
        AUDIT_TS_KEY,
        AUDIT_ENTITY_KEY,
        AUDIT_DEVICE_KEY,
        AUDIT_OLD_KEY,
        AUDIT_NEW_KEY,
        AUDIT_SEVERITY_KEY,
        AUDIT_ACTION_KEY,
        AUDIT_SOURCE_KEY,
    }
)


class StorageError(Exception):
    """A write could not be verified; the original file is untouched."""


def _utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_ts(value: Any) -> str:
    """Parse an ISO timestamp into canonical UTC ISO text; reject the rest."""
    if not isinstance(value, str) or not _TS_RE.fullmatch(value.strip()):
        raise RecordError(AUDIT_TS_KEY, "invalid_ts")
    text = value.strip().replace("Z", "+00:00")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise RecordError(AUDIT_TS_KEY, "invalid_ts") from None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).isoformat()


def parse_ts(value: str) -> datetime:
    """Parse canonical (or loose ISO) audit text back into an aware datetime."""
    text = value.strip().replace("Z", "+00:00")
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def validate_audit_record(raw: Any) -> dict[str, Any]:
    """Validate + normalize one audit record; all fields bounded scalars."""
    if not isinstance(raw, Mapping):
        raise RecordError("base", "invalid_audit_record")
    unknown = set(raw) - _RECORD_KEYS
    if unknown:
        raise RecordError("base", "unexpected_key")
    ts = normalize_ts(raw.get(AUDIT_TS_KEY))
    entity_id = raw.get(AUDIT_ENTITY_KEY)
    if not isinstance(entity_id, str) or not entity_id.strip():
        raise RecordError(AUDIT_ENTITY_KEY, "invalid_entity_id")
    entity_id = entity_id.strip()
    if len(entity_id) > MAX_AUDIT_ENTITY_CHARS:
        raise RecordError(AUDIT_ENTITY_KEY, "invalid_entity_id")
    device_id = raw.get(AUDIT_DEVICE_KEY)
    if not isinstance(device_id, str) or not device_id.strip():
        raise RecordError(AUDIT_DEVICE_KEY, "invalid_device_id")
    device_id = device_id.strip()

    def _bounded(key: str, limit: int) -> str:
        value = raw.get(key)
        if value is None:
            return ""
        if not isinstance(value, str):
            raise RecordError(key, f"invalid_{key}")
        text = value.strip()
        if len(text) > limit:
            raise RecordError(key, f"invalid_{key}")
        # Control characters would corrupt the JSONL line structure.
        if any(ord(ch) < 32 and ch not in "\t" for ch in text):
            raise RecordError(key, f"invalid_{key}")
        return text

    old_value = _bounded(AUDIT_OLD_KEY, MAX_AUDIT_VALUE_CHARS)
    new_value = _bounded(AUDIT_NEW_KEY, MAX_AUDIT_VALUE_CHARS)
    severity = raw.get(AUDIT_SEVERITY_KEY)
    if severity is None:
        severity = ""
    if not isinstance(severity, str) or (severity and severity not in SEVERITY_LEVELS):
        raise RecordError(AUDIT_SEVERITY_KEY, "invalid_severity")
    action = _bounded(AUDIT_ACTION_KEY, MAX_AUDIT_ACTION_CHARS)
    source = raw.get(AUDIT_SOURCE_KEY)
    if source not in AUDIT_SOURCES:
        raise RecordError(AUDIT_SOURCE_KEY, "invalid_source")
    return {
        AUDIT_TS_KEY: ts,
        AUDIT_ENTITY_KEY: entity_id,
        AUDIT_DEVICE_KEY: device_id,
        AUDIT_OLD_KEY: old_value,
        AUDIT_NEW_KEY: new_value,
        AUDIT_SEVERITY_KEY: severity,
        AUDIT_ACTION_KEY: action,
        AUDIT_SOURCE_KEY: source,
    }


class AuditRing:
    """In-memory bounded ledger; newest records survive compaction."""

    def __init__(
        self,
        records: Iterable[Mapping[str, Any]] = (),
        max_records: int = MAX_AUDIT_RECORDS,
    ) -> None:
        self.max_records = max_records
        self.records: list[dict[str, Any]] = [
            validate_audit_record(item) for item in records
        ][-max_records:]

    def __len__(self) -> int:
        return len(self.records)

    def append(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        """Validate + append; trims the oldest when over the ring cap."""
        record = validate_audit_record(raw)
        self.records.append(record)
        if len(self.records) > self.max_records:
            del self.records[: len(self.records) - self.max_records]
        return record

    def query(
        self,
        *,
        device_id: str | None = None,
        severity: str | None = None,
        days: int | None = None,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """AND-composed filters; ``days`` is a trailing time window."""
        cutoff = None
        if days is not None:
            base = now if now is not None else _utcnow()
            cutoff = base - timedelta(days=days)
        rows: list[dict[str, Any]] = []
        for record in self.records:
            if device_id is not None and record[AUDIT_DEVICE_KEY] != device_id:
                continue
            if severity is not None and record[AUDIT_SEVERITY_KEY] != severity:
                continue
            if cutoff is not None and parse_ts(record[AUDIT_TS_KEY]) < cutoff:
                continue
            rows.append(record)
        return rows

    def recent(self, device_id: str, limit: int) -> list[dict[str, Any]]:
        """Newest ``limit`` rows for one device (drawer subset source)."""
        rows = [
            record
            for record in self.records
            if record[AUDIT_DEVICE_KEY] == device_id
        ]
        return rows[-limit:][::-1]  # newest first

    def compact(
        self, retention_days: int, now: datetime | None = None
    ) -> list[dict[str, Any]]:
        """Drop records older than the retention window; return the survivors."""
        base = now if now is not None else _utcnow()
        cutoff = base - timedelta(days=retention_days)
        kept = [
            record
            for record in self.records
            if parse_ts(record[AUDIT_TS_KEY]) >= cutoff
        ][-self.max_records :]
        self.records = kept
        return kept


def parse_jsonl(text: str) -> tuple[list[dict[str, Any]], int]:
    """Parse JSONL tolerantly: corrupt/unparseable lines are skipped+counted."""
    records: list[dict[str, Any]] = []
    corrupt = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            records.append(validate_audit_record(item))
        except (ValueError, RecordError):
            corrupt += 1
    return records, corrupt


def render_jsonl(records: Sequence[Mapping[str, Any]]) -> str:
    """Canonical JSONL: compact JSON, sorted keys, one record per line."""
    lines = [
        json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for record in records
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def render_csv(records: Sequence[Mapping[str, Any]]) -> str:
    """Canonical CSV bytes-as-text: same records → identical output."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(AUDIT_CSV_COLUMNS)
    for record in records[:MAX_AUDIT_EXPORT_RECORDS]:
        writer.writerow([record.get(column, "") for column in AUDIT_CSV_COLUMNS])
    return buffer.getvalue()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# -- thin file layer (synchronous; HA calls these via executor) ---------------


def load_audit_file(path: str) -> tuple[AuditRing, int, bool]:
    """Load the ledger; returns (ring, corrupt_count, file_existed)."""
    if not os.path.exists(path):
        return AuditRing(), 0, False
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return AuditRing(), 0, True
    records, corrupt = parse_jsonl(text)
    return AuditRing(records), corrupt, True


def append_audit_line(path: str, record: Mapping[str, Any]) -> None:
    """Append one validated record; OSError propagates to the caller."""
    validated = validate_audit_record(record)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    line = json.dumps(
        validated, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def compact_audit_file(path: str, records: Sequence[Mapping[str, Any]]) -> None:
    """Atomically rewrite the ledger with ``records`` (the rollback boundary).

    Writes a temp file in the same directory, fsyncs, reads it back and
    verifies (parse + count match) BEFORE ``os.replace`` swaps it in. Any
    failure leaves the original file untouched and removes the temp file.
    """
    validated = [validate_audit_record(item) for item in records]
    text = render_jsonl(validated)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(dir=parent or ".", prefix=".audit-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        # Readback verification: never trust the write alone.
        with open(temp_path, encoding="utf-8") as handle:
            parsed, corrupt = parse_jsonl(handle.read())
        if corrupt or len(parsed) != len(validated):
            raise StorageError("audit compaction verification failed")
        os.replace(temp_path, path)
    except Exception:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise