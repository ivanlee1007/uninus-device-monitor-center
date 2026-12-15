"""Global severity rule model: validation and normalization.

Pure — no Home Assistant imports. Rules live in the entry options as an
ordered list and are matched top-down, first hit wins (docs/02 §6,
docs/03 §2.1). Condition types are ``domain``, ``device_class`` and
``entity_id``; each rule may carry an optional numeric ``threshold`` that
further gates the match.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .const import (
    COLOR_PATTERN,
    MAX_CONDITION_VALUE_LENGTH,
    RULE_COLOR_KEY,
    RULE_CONDITION_KEY,
    RULE_CONDITION_TYPE_KEY,
    RULE_CONDITION_VALUE_KEY,
    RULE_SEVERITY_KEY,
    RULE_THRESHOLD_KEY,
    SEVERITY_CONDITION_TYPES,
    THRESHOLD_OP_KEY,
    THRESHOLD_OPS,
    THRESHOLD_VALUE_KEY,
    USER_SEVERITY_CHOICES,
)
from .records import RecordError, clean_text

CONDITION_VALUE_RE = re.compile(r"^[a-z0-9_]+$")
ENTITY_ID_VALUE_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
COLOR_RE = re.compile(COLOR_PATTERN)

_RULE_KEYS = frozenset(
    {RULE_CONDITION_KEY, RULE_THRESHOLD_KEY, RULE_SEVERITY_KEY, RULE_COLOR_KEY}
)
_CONDITION_KEYS = frozenset(
    {RULE_CONDITION_TYPE_KEY, RULE_CONDITION_VALUE_KEY}
)
_THRESHOLD_KEYS = frozenset(
    {THRESHOLD_OP_KEY, THRESHOLD_VALUE_KEY}
)


def validate_severity_rule(raw: Any) -> dict[str, Any]:
    """Validate and normalize one ordered rule.

    Raises RecordError with canonical keys; callers (options flow, runtime
    cache) map them onto their own form fields or fall back to defaults.
    """
    if not isinstance(raw, Mapping):
        raise RecordError(RULE_CONDITION_KEY, "invalid_rule")
    unknown = set(raw) - _RULE_KEYS
    if unknown:
        raise RecordError("base", "unexpected_key")
    condition = raw.get(RULE_CONDITION_KEY)
    if not isinstance(condition, Mapping):
        raise RecordError(RULE_CONDITION_KEY, "invalid_condition")
    cond_unknown = set(condition) - _CONDITION_KEYS
    if cond_unknown:
        raise RecordError(RULE_CONDITION_KEY, "unexpected_key")
    cond_type = clean_text(condition.get(RULE_CONDITION_TYPE_KEY)).lower()
    if cond_type not in SEVERITY_CONDITION_TYPES:
        raise RecordError(RULE_CONDITION_TYPE_KEY, "invalid_condition_type")
    cond_value = clean_text(condition.get(RULE_CONDITION_VALUE_KEY)).lower()
    if cond_type == "entity_id":
        # entity_id is "domain.object_id" — the single dot is required.
        if not cond_value or not ENTITY_ID_VALUE_RE.fullmatch(cond_value):
            raise RecordError(RULE_CONDITION_VALUE_KEY, "invalid_condition_value")
    elif (
        not cond_value
        or len(cond_value) > MAX_CONDITION_VALUE_LENGTH
        or not CONDITION_VALUE_RE.fullmatch(cond_value)
    ):
        raise RecordError(RULE_CONDITION_VALUE_KEY, "invalid_condition_value")
    severity = clean_text(raw.get(RULE_SEVERITY_KEY))
    # offline is system-owned: rules never target it (docs/03 §3.1).
    if severity not in USER_SEVERITY_CHOICES:
        raise RecordError(RULE_SEVERITY_KEY, "invalid_severity")
    color = clean_text(raw.get(RULE_COLOR_KEY)).lower()
    if not COLOR_RE.fullmatch(color):
        raise RecordError(RULE_COLOR_KEY, "invalid_color")
    result: dict[str, Any] = {
        RULE_CONDITION_KEY: {
            RULE_CONDITION_TYPE_KEY: cond_type,
            RULE_CONDITION_VALUE_KEY: cond_value,
        },
        RULE_SEVERITY_KEY: severity,
        RULE_COLOR_KEY: color,
    }
    threshold_raw = raw.get(RULE_THRESHOLD_KEY)
    if threshold_raw is not None:
        result[RULE_THRESHOLD_KEY] = _validate_threshold(threshold_raw)
    return result


def _validate_threshold(raw: Any) -> dict[str, Any]:
    """Validate the optional numeric gate; the value normalizes to float."""
    if not isinstance(raw, Mapping):
        raise RecordError(RULE_THRESHOLD_KEY, "invalid_threshold")
    unknown = set(raw) - _THRESHOLD_KEYS
    if unknown:
        raise RecordError(RULE_THRESHOLD_KEY, "unexpected_key")
    op = clean_text(raw.get(THRESHOLD_OP_KEY))
    if op not in THRESHOLD_OPS:
        raise RecordError(RULE_THRESHOLD_KEY, "invalid_threshold_op")
    num = _as_float(raw.get(THRESHOLD_VALUE_KEY))
    if num is None:
        raise RecordError(RULE_THRESHOLD_KEY, "invalid_threshold_value")
    return {THRESHOLD_OP_KEY: op, THRESHOLD_VALUE_KEY: num}


def _as_float(value: Any) -> float | None:
    """Coerce a submitted threshold value to float (None when not numeric)."""
    if isinstance(value, bool):
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def validate_severity_rules(raw: Any) -> list[dict[str, Any]]:
    """Validate the ordered rule list; ``None``/absent yields the empty list.

    Order is preserved verbatim — it is the match priority (first hit wins).
    """
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise RecordError(RULE_CONDITION_KEY, "invalid_rules")
    return [validate_severity_rule(item) for item in raw]