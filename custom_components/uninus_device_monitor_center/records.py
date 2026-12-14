"""Device record model and pure validation.

Deliberately free of Home Assistant imports so the identity/validation
contract can be unit-tested without Core (docs/03 §3.1). Stored subentry
data and submitted form payloads flow through the same validators.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .const import (
    CONF_DEVICE_ID,
    CONF_GROUP_ID,
    CONF_LABELS,
    CONF_NAME,
    CONF_REP_ATTRIBUTE,
    CONF_REP_ENTITY,
    CONF_REP_MODE,
    DISPLAY_MODES,
    GROUP_ID_PATTERN,
    LABEL_ATTRIBUTE_KEY,
    LABEL_ENTITY_KEY,
    LABEL_MODE_KEY,
    LABEL_SEVERITY_KEY,
    MAX_DEVICE_ID_LENGTH,
    MAX_NAME_LENGTH,
    USER_SEVERITY_CHOICES,
)

ENTITY_ID_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
DEVICE_ID_RE = re.compile(r"^[0-9a-zA-Z_-]+$")
GROUP_ID_RE = re.compile(GROUP_ID_PATTERN)

CORE_KEYS = frozenset(
    {
        CONF_NAME,
        CONF_DEVICE_ID,
        CONF_REP_ENTITY,
        CONF_REP_MODE,
        CONF_REP_ATTRIBUTE,
        CONF_LABELS,
        CONF_GROUP_ID,
    }
)
LABEL_KEYS = frozenset(
    {LABEL_ENTITY_KEY, LABEL_MODE_KEY, LABEL_ATTRIBUTE_KEY, LABEL_SEVERITY_KEY}
)


class RecordError(ValueError):
    """Validation failure carrying a machine-readable field and reason."""

    def __init__(self, field: str, reason: str) -> None:
        self.field = field
        self.reason = reason
        super().__init__(f"{field}: {reason}")


def clean_text(value: Any) -> str:
    """Normalize a submitted value to a trimmed string ('' when absent)."""
    return value.strip() if isinstance(value, str) else ""


def validate_label_payload(raw: Any) -> dict[str, Any]:
    """Validate and normalize one label record.

    Raises RecordError with canonical keys (entity_id/mode/attribute);
    callers map them onto their own form field names.
    """
    if not isinstance(raw, Mapping):
        raise RecordError(LABEL_ENTITY_KEY, "invalid_label")
    unknown = set(raw) - LABEL_KEYS
    if unknown:
        raise RecordError("base", "unexpected_key")
    entity_id = clean_text(raw.get(LABEL_ENTITY_KEY))
    if not ENTITY_ID_RE.fullmatch(entity_id):
        raise RecordError(LABEL_ENTITY_KEY, "invalid_entity_id")
    mode = clean_text(raw.get(LABEL_MODE_KEY)) or "state"
    if mode not in DISPLAY_MODES:
        raise RecordError(LABEL_MODE_KEY, "invalid_mode")
    attribute = clean_text(raw.get(LABEL_ATTRIBUTE_KEY)) or None
    if mode == "attribute" and attribute is None:
        raise RecordError(LABEL_ATTRIBUTE_KEY, "attribute_required")
    if mode != "attribute":
        attribute = None
    # Custom severity (M3): empty/absent = follow the global type rules.
    # ``offline`` is system-owned and never a valid custom choice.
    severity = clean_text(raw.get(LABEL_SEVERITY_KEY)) or None
    if severity is not None and severity not in USER_SEVERITY_CHOICES:
        raise RecordError(LABEL_SEVERITY_KEY, "invalid_severity")
    return {
        LABEL_ENTITY_KEY: entity_id,
        LABEL_MODE_KEY: mode,
        LABEL_ATTRIBUTE_KEY: attribute,
        LABEL_SEVERITY_KEY: severity,
    }


def validate_core_payload(raw: Any) -> dict[str, Any]:
    """Validate and normalize a device subentry payload (core + labels)."""
    if not isinstance(raw, Mapping):
        raise RecordError("base", "invalid_payload")
    unknown = set(raw) - CORE_KEYS
    if unknown:
        raise RecordError("base", "unexpected_key")
    name = clean_text(raw.get(CONF_NAME)) or None
    if name is not None and len(name) > MAX_NAME_LENGTH:
        raise RecordError(CONF_NAME, "name_too_long")
    device_id = clean_text(raw.get(CONF_DEVICE_ID))
    if not device_id:
        raise RecordError(CONF_DEVICE_ID, "device_required")
    if len(device_id) > MAX_DEVICE_ID_LENGTH or not DEVICE_ID_RE.fullmatch(device_id):
        raise RecordError(CONF_DEVICE_ID, "invalid_device_id")
    rep_entity = clean_text(raw.get(CONF_REP_ENTITY))
    if not ENTITY_ID_RE.fullmatch(rep_entity):
        raise RecordError(CONF_REP_ENTITY, "invalid_entity_id")
    rep_mode = clean_text(raw.get(CONF_REP_MODE)) or "state"
    if rep_mode not in DISPLAY_MODES:
        raise RecordError(CONF_REP_MODE, "invalid_mode")
    rep_attribute = clean_text(raw.get(CONF_REP_ATTRIBUTE)) or None
    if rep_mode == "attribute" and rep_attribute is None:
        raise RecordError(CONF_REP_ATTRIBUTE, "attribute_required")
    if rep_mode != "attribute":
        rep_attribute = None
    # M6 group membership (docs/03 §2.1): optional; a dangling id is fine
    # (projects as "no group"), a malformed id means tampering.
    group_id = clean_text(raw.get(CONF_GROUP_ID)) or None
    if group_id is not None:
        if len(group_id) > 64 or not GROUP_ID_RE.fullmatch(group_id):
            raise RecordError(CONF_GROUP_ID, "invalid_group_id")
    raw_labels = raw.get(CONF_LABELS) or []
    if not isinstance(raw_labels, list):
        raise RecordError(CONF_LABELS, "invalid_labels")
    labels: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw_labels:
        label = validate_label_payload(item)
        if label[LABEL_ENTITY_KEY] in seen:
            raise RecordError(CONF_LABELS, "duplicate_label_entity")
        seen.add(label[LABEL_ENTITY_KEY])
        labels.append(label)
    return {
        CONF_NAME: name,
        CONF_DEVICE_ID: device_id,
        CONF_REP_ENTITY: rep_entity,
        CONF_REP_MODE: rep_mode,
        CONF_REP_ATTRIBUTE: rep_attribute,
        CONF_LABELS: labels,
        CONF_GROUP_ID: group_id,
    }


@dataclass(frozen=True)
class LabelRecord:
    """One normalized sub-label of a monitored device."""

    entity_id: str
    mode: str
    attribute: str | None = None
    severity: str | None = None  # None = follow the global type rules (M3)

    def as_dict(self) -> dict[str, Any]:
        return {
            LABEL_ENTITY_KEY: self.entity_id,
            LABEL_MODE_KEY: self.mode,
            LABEL_ATTRIBUTE_KEY: self.attribute,
            LABEL_SEVERITY_KEY: self.severity,
        }


@dataclass(frozen=True)
class DeviceRecord:
    """Parsed view of one valid device subentry, keyed by subentry_id."""

    subentry_id: str
    title: str
    name: str | None
    device_id: str
    rep_entity: str
    rep_mode: str
    rep_attribute: str | None
    labels: tuple[LabelRecord, ...]
    group_id: str | None = None  # M6: dangling ids project as "no group"

    @classmethod
    def from_subentry(
        cls, subentry_id: str, title: str, data: Mapping[str, Any]
    ) -> DeviceRecord:
        """Parse stored subentry data; raises RecordError when malformed."""
        payload = validate_core_payload(data)
        return cls(
            subentry_id=subentry_id,
            title=title,
            name=payload[CONF_NAME],
            device_id=payload[CONF_DEVICE_ID],
            rep_entity=payload[CONF_REP_ENTITY],
            rep_mode=payload[CONF_REP_MODE],
            rep_attribute=payload[CONF_REP_ATTRIBUTE],
            labels=tuple(LabelRecord(**item) for item in payload[CONF_LABELS]),
            group_id=payload[CONF_GROUP_ID],
        )

    @property
    def monitored_entity_ids(self) -> tuple[str, ...]:
        """Unique entity ids of rep + labels, first-seen order preserved."""
        ids = [self.rep_entity] + [label.entity_id for label in self.labels]
        return tuple(dict.fromkeys(ids))