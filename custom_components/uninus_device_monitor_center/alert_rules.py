"""Alert rule model: severity-level binding + bounded service action (M5).

Pure — no Home Assistant imports. Ported patterns from the lineage repo
(Apache-2.0, ``uninus_device_monitor/alerting.py``): bounded literal JSON,
template-free strings, and data/target key disjointness (dispatch merges
``{**data, **target}`` — overlapping keys would corrupt the target). The
registry-backed checks (service registered, target resolvable) live on the
HA side (options-flow picker + dispatch re-validation), per docs/03 §3.2
「handler 端再驗證一次(UI selector 不可信)」.

Trigger semantics (docs/03 §3.2): a device whose evaluated severity EQUALS
the rule's bound level fires that rule — entering via a transition or
holding via the 5-second tick both funnel through the same cooldown gate.
``offline`` is a valid trigger level here (device-down notifications), even
though severity rules and label custom levels exclude it.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from typing import Any

from .const import (
    ALERT_RULE_COOLDOWN_KEY,
    ALERT_RULE_DATA_KEY,
    ALERT_RULE_ENABLED_KEY,
    ALERT_RULE_ID_KEY,
    ALERT_RULE_SERVICE_KEY,
    ALERT_RULE_SEVERITY_KEY,
    ALERT_RULE_TARGET_KEY,
    ALERT_TRIGGER_LEVELS,
)
from .records import RecordError

MAX_ALERT_RULES = 50
MAX_COOLDOWN_SECONDS = 604800  # one week (lineage repo bound)
DEFAULT_COOLDOWN_SECONDS = 1800  # docs/02 §9: 冷卻/靜音預設 30 分鐘
MAX_SERVICE_LENGTH = 255
MAX_TARGET_LIST = 50
MAX_TARGET_ID_LENGTH = 255
MAX_DATA_JSON_BYTES = 16384  # lineage repo bound
MAX_ACTION_NODES = 512
MAX_ACTION_DEPTH = 8

SERVICE_RE = re.compile(r"^[a-z_][a-z0-9_]*\.[a-z0-9_]+$")
RULE_ID_RE = re.compile(r"^[a-z0-9_-]{1,64}$")
REGISTRY_ID_RE = re.compile(r"^[0-9a-zA-Z_-]+$")
ENTITY_ID_SHAPE_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
REGISTRY_UUID_RE = re.compile(r"^[a-f0-9]{32}$")

ALERT_RULE_KEYS = frozenset(
    {
        ALERT_RULE_ID_KEY,
        ALERT_RULE_SEVERITY_KEY,
        ALERT_RULE_SERVICE_KEY,
        ALERT_RULE_TARGET_KEY,
        ALERT_RULE_DATA_KEY,
        ALERT_RULE_COOLDOWN_KEY,
        ALERT_RULE_ENABLED_KEY,
    }
)
TARGET_KEYS = frozenset({"entity_id", "device_id", "area_id", "label_id"})
_TEMPLATE_MARKERS = ("{{", "{%", "{#")


def _bounded_text(value: Any, field: str) -> str:
    """Bounded literal string: no control characters, no template markers."""
    if not isinstance(value, str):
        raise RecordError(field, "invalid_target" if field == "target" else "invalid_data")
    if (
        len(value) > MAX_TARGET_ID_LENGTH
        or any(ord(char) < 32 for char in value)
        or any(marker in value for marker in _TEMPLATE_MARKERS)
    ):
        raise RecordError(field, "invalid_data")
    return value.strip()


def _visit(value: Any, depth: int, counter: list[int], field: str) -> None:
    """Lineage-repo bounded-JSON visit: node/depth caps, no templates."""
    counter[0] += 1
    if counter[0] > MAX_ACTION_NODES or depth > MAX_ACTION_DEPTH:
        raise RecordError(field, "invalid_data")
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise RecordError(field, "invalid_data")
            _visit(key, depth + 1, counter, field)
            _visit(item, depth + 1, counter, field)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _visit(item, depth + 1, counter, field)
    elif isinstance(value, str):
        if any(marker in value for marker in _TEMPLATE_MARKERS):
            raise RecordError(field, "invalid_data")
    elif value is None or isinstance(value, bool):
        pass
    elif isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise RecordError(field, "invalid_data")
    else:
        raise RecordError(field, "invalid_data")


def _validate_target(raw: Any) -> dict[str, list[str]]:
    if not isinstance(raw, Mapping):
        raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
    unknown = set(raw) - TARGET_KEYS
    if unknown:
        raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
    target: dict[str, list[str]] = {}
    for field in ("entity_id", "device_id", "area_id", "label_id"):
        value = raw.get(field)
        if value is None:
            continue
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, (list, tuple)) or len(value) > MAX_TARGET_LIST:
            raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
        items: list[str] = []
        for item in value:
            if not isinstance(item, str) or len(item) > MAX_TARGET_ID_LENGTH:
                raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
            item = item.strip()
            if field == "entity_id":
                # entity id shape OR entity registry uuid (Core target schema)
                if not (
                    ENTITY_ID_SHAPE_RE.fullmatch(item)
                    or REGISTRY_UUID_RE.fullmatch(item)
                ):
                    raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
            elif not REGISTRY_ID_RE.fullmatch(item):
                raise RecordError(ALERT_RULE_TARGET_KEY, "invalid_target")
            if item and item not in items:
                items.append(item)
        if items:
            target[field] = items
    return target


def _validate_data(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise RecordError(ALERT_RULE_DATA_KEY, "invalid_data")
    counter = [0]
    _visit(dict(raw), 0, counter, ALERT_RULE_DATA_KEY)
    try:
        size = len(
            json.dumps(dict(raw), ensure_ascii=False, allow_nan=False).encode("utf-8")
        )
    except (TypeError, ValueError) as err:
        raise RecordError(ALERT_RULE_DATA_KEY, "invalid_data") from err
    if size > MAX_DATA_JSON_BYTES:
        raise RecordError(ALERT_RULE_DATA_KEY, "invalid_data")
    return dict(raw)


def validate_alert_rule(raw: Any) -> dict[str, Any]:
    """Validate and normalize one alert rule.

    Raises RecordError with canonical keys; the options flow maps them onto
    form fields, the runtime cache falls back to no rules.
    """
    if not isinstance(raw, Mapping):
        raise RecordError(ALERT_RULE_ID_KEY, "invalid_alert_rule")
    unknown = set(raw) - ALERT_RULE_KEYS
    if unknown:
        raise RecordError("base", "unexpected_key")
    rule_id = raw.get(ALERT_RULE_ID_KEY)
    if not isinstance(rule_id, str) or not RULE_ID_RE.fullmatch(rule_id):
        raise RecordError(ALERT_RULE_ID_KEY, "invalid_alert_rule")
    severity = raw.get(ALERT_RULE_SEVERITY_KEY)
    if severity not in ALERT_TRIGGER_LEVELS:
        raise RecordError(ALERT_RULE_SEVERITY_KEY, "invalid_severity")
    service = raw.get(ALERT_RULE_SERVICE_KEY)
    if (
        not isinstance(service, str)
        or len(service) > MAX_SERVICE_LENGTH
        or not SERVICE_RE.fullmatch(service.strip())
    ):
        raise RecordError(ALERT_RULE_SERVICE_KEY, "invalid_service")
    target = _validate_target(raw.get(ALERT_RULE_TARGET_KEY))
    data = _validate_data(raw.get(ALERT_RULE_DATA_KEY))
    # Dispatch merges {**data, **target} — overlapping keys would corrupt it.
    if set(data) & set(target):
        raise RecordError(ALERT_RULE_DATA_KEY, "invalid_data")
    cooldown = raw.get(ALERT_RULE_COOLDOWN_KEY, DEFAULT_COOLDOWN_SECONDS)
    if isinstance(cooldown, bool) or not isinstance(cooldown, int):
        raise RecordError(ALERT_RULE_COOLDOWN_KEY, "invalid_cooldown")
    if not 0 <= cooldown <= MAX_COOLDOWN_SECONDS:
        raise RecordError(ALERT_RULE_COOLDOWN_KEY, "invalid_cooldown")
    enabled = raw.get(ALERT_RULE_ENABLED_KEY, True)
    if not isinstance(enabled, bool):
        raise RecordError(ALERT_RULE_ENABLED_KEY, "invalid_alert_rule")
    return {
        ALERT_RULE_ID_KEY: rule_id,
        ALERT_RULE_SEVERITY_KEY: severity,
        ALERT_RULE_SERVICE_KEY: service.strip(),
        ALERT_RULE_TARGET_KEY: target,
        ALERT_RULE_DATA_KEY: data,
        ALERT_RULE_COOLDOWN_KEY: cooldown,
        ALERT_RULE_ENABLED_KEY: enabled,
    }


def validate_alert_rules(raw: Any) -> list[dict[str, Any]]:
    """Validate the rule list; ``None``/absent yields the empty list.

    Order carries no semantics here (alert rules match by level, not
    first-hit), but it is preserved verbatim for stable UI display.
    """
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise RecordError(ALERT_RULE_ID_KEY, "invalid_alert_rules")
    if len(raw) > MAX_ALERT_RULES:
        raise RecordError(ALERT_RULE_ID_KEY, "invalid_alert_rules")
    return [validate_alert_rule(item) for item in raw]