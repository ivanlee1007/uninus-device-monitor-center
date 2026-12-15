"""Pure severity evaluation for monitored entities (docs/02 §6, docs/03 §3.1).

No Home Assistant imports. This module is the SINGLE source of severity
reason codes: the snapshot builder projects its results verbatim so the
card never re-derives rules (prevents front/back-end drift).

Fixed rules (docs/03 §3.1):
- a missing state or ``unavailable`` → ``offline`` (always, overrides rules
  and custom label levels);
- ``unknown``/empty state is never treated as a benign "off": without a rule
  hit it floors at ``info``;
- otherwise the ordered rules match top-down, first hit wins. A rule's
  condition type is ``domain``, ``device_class`` or ``entity_id``; an
  optional numeric ``threshold`` further gates the match and never fires
  on a non-numeric state.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .const import (
    DEFAULT_SEVERITY_COLORS,
    REASON_LABEL_CUSTOM,
    REASON_NO_RULE,
    REASON_RULE_MATCHED,
    REASON_STATE_MISSING,
    REASON_STATE_UNAVAILABLE,
    REASON_STATE_UNKNOWN,
    SEVERITY_LEVELS,
    SEVERITY_RANK,
    USER_SEVERITY_CHOICES,
)

_UNAVAILABLE = "unavailable"
_UNKNOWN = "unknown"


def normalized_state(state: Any) -> str:
    """Shared state normalization (empty string for non-string states)."""
    return state.strip().lower() if isinstance(state, str) else ""


def evaluate_entity(
    *,
    state: Any,
    domain: str | None = None,
    device_class: str | None = None,
    entity_id: str | None = None,
    rules: Sequence[Mapping[str, Any]] = (),
    custom_level: str | None = None,
) -> dict[str, Any]:
    """Evaluate one entity slot; returns ``{"level", "color", "reason"}``.

    ``custom_level`` applies only to readable, available states (the label
    "custom level" choice); fixed offline outcomes always win.
    """
    normalized = normalized_state(state)
    if state is None:
        level, color, reason = "offline", _default_color("offline"), REASON_STATE_MISSING
    elif normalized == _UNAVAILABLE:
        level, color, reason = (
            "offline",
            _default_color("offline"),
            REASON_STATE_UNAVAILABLE,
        )
    elif isinstance(custom_level, str) and custom_level in USER_SEVERITY_CHOICES:
        level = custom_level
        color = _default_color(level)
        reason = REASON_LABEL_CUSTOM
    else:
        level = None
        matched_index = None
        matched_rule: Mapping[str, Any] | None = None
        for index, rule in enumerate(rules):
            if not isinstance(rule, Mapping):
                continue
            condition = rule.get("condition")
            if not isinstance(condition, Mapping):
                continue
            cond_type = condition.get("type")
            cond_value = condition.get("value")
            if cond_type == "domain":
                type_ok = domain is not None and domain == cond_value
            elif cond_type == "device_class":
                type_ok = device_class is not None and device_class == cond_value
            elif cond_type == "entity_id":
                type_ok = entity_id is not None and entity_id == cond_value
            else:
                type_ok = False
            if not type_ok:
                continue
            if not _threshold_passes(rule.get("threshold"), normalized):
                continue
            level = rule.get("severity")
            matched_index, matched_rule = index, rule
            break
        if level is not None and matched_rule is not None:
            raw_color = matched_rule.get("color")
            color = raw_color if isinstance(raw_color, str) else _default_color(level)
            reason = f"{REASON_RULE_MATCHED}#{matched_index}"
        elif normalized in (_UNKNOWN, ""):
            # unknown is not "off": floor at info so it never looks benign.
            level, color, reason = "info", _default_color("info"), REASON_STATE_UNKNOWN
        else:
            level, color, reason = "normal", _default_color("normal"), REASON_NO_RULE
    return {"level": level, "color": color, "reason": reason}


def _parse_number(value: Any) -> float | None:
    """float() that tolerates non-numeric input (returns None)."""
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _threshold_passes(threshold: Any, normalized: str) -> bool:
    """True when the rule carries no threshold, or the numeric state crosses it.

    A threshold rule never matches a non-numeric state (``on``/``off``/text):
    there is no number to compare, so such rules simply fall through.
    """
    if threshold is None:
        return True
    if not isinstance(threshold, Mapping):
        return False
    limit = _parse_number(threshold.get("value"))
    value = _parse_number(normalized)
    if limit is None or value is None:
        return False
    op = threshold.get("op")
    if op == "<":
        return value < limit
    if op == "<=":
        return value <= limit
    if op == ">":
        return value > limit
    if op == ">=":
        return value >= limit
    return False


def aggregate_device_level(
    severities: Iterable[Mapping[str, Any] | None],
) -> dict[str, Any] | None:
    """Worst slot severity for a device (rank order, offline worst).

    Returns ``None`` when no slot was projected (e.g. all entities filtered
    by permissions) — the card then renders a neutral device card.
    """
    worst: dict[str, Any] | None = None
    for severity in severities:
        if not isinstance(severity, Mapping):
            continue
        level = severity.get("level")
        if level not in SEVERITY_RANK:
            continue
        if worst is None or SEVERITY_RANK[level] > SEVERITY_RANK[worst["level"]]:
            worst = dict(severity)
    return worst


def count_severities(devices: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Per-level device counts for the KPI header (docs/02 §2)."""
    counts = {level: 0 for level in SEVERITY_LEVELS}
    for device in devices:
        severity = device.get("severity") if isinstance(device, Mapping) else None
        level = severity.get("level") if isinstance(severity, Mapping) else None
        if level in counts:
            counts[level] += 1
    return counts


def _default_color(level: str) -> str:
    return DEFAULT_SEVERITY_COLORS.get(level, DEFAULT_SEVERITY_COLORS["offline"])