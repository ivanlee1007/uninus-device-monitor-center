"""Pure snapshot projection for the monitoring-center WebSocket feed.

No Home Assistant imports: the builder receives providers as callables so
every rule (bounded scalars, permission filtering, timestamp normalization)
is unit-testable in isolation (docs/03 §3.4). Health/severity evaluation is
deliberately absent until M3; M2 projects availability and raw values only.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from .const import (
    SCHEMA_VERSION,
    SEVERITY_LEVELS,
    SNAPSHOT_TEXT_MAX_CHARS,
    SNAPSHOT_VALUE_MAX_CHARS,
)
from .health import aggregate_device_level, count_severities, evaluate_entity
from .records import DeviceRecord

# entity_id -> HA State | None
StateProvider = Callable[[str], Any]
# device_id -> allowlisted registry fields (name/manufacturer/model) | None
DeviceNameProvider = Callable[[str], Mapping[str, Any] | None]
# entity_id -> registry meta (name/domain/device_class) | None
EntityMetaProvider = Callable[[str], Mapping[str, Any] | None]
# entity_id -> whether the requesting user may read it
CanRead = Callable[[str], bool]

# One center = (entry_id, title, device records, quarantined invalid records,
# ordered global severity rules from the entry options, ordered display-order
# subentry ids from the entry options). Both option lists are "contain the
# key" semantics: absent → empty (defaults), docs/03 §2.1.
CenterInput = tuple[
    str,
    str,
    Sequence[DeviceRecord],
    Sequence[Mapping[str, str]],
    Sequence[Mapping[str, Any]],
    Sequence[str],
]

UNAVAILABLE_STATES = frozenset({"unavailable"})


def scalarize(value: Any) -> str | int | float | bool | None:
    """Bounded scalar projection; nested containers are never embedded."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return value[:SNAPSHOT_VALUE_MAX_CHARS]
    return None


def iso_timestamp(value: Any) -> str | None:
    """Normalize timestamps; emit only when tzinfo AND utc offset are valid."""
    if isinstance(value, datetime) and value.tzinfo is not None:
        try:
            if value.utcoffset() is None:
                return None
        except ValueError:
            return None
        return value.isoformat()
    return None


def text_or_none(value: Any, limit: int = SNAPSHOT_TEXT_MAX_CHARS) -> str | None:
    """Bounded text projection for registry names and titles."""
    if isinstance(value, str) and value:
        return value[:limit]
    return None


def project_entity(
    entity_id: str,
    mode: str,
    attribute: str | None,
    state_provider: StateProvider,
    can_read: CanRead,
    entity_meta_provider: EntityMetaProvider | None = None,
    severity_rules: Sequence[Mapping[str, Any]] = (),
    custom_severity: str | None = None,
) -> dict[str, Any] | None:
    """Project one monitored entity slot; ``None`` when unreadable (filtered).

    Filtering happens before any state or registry read, so a non-reader
    never sees values, timestamps, names, severity, or availability for
    entities it may not read. Severity comes from health.py — the single
    source of reason codes — and is carried verbatim for the card (the card
    never re-derives rules).
    """
    if not can_read(entity_id):
        return None
    meta: Mapping[str, Any] = {}
    if entity_meta_provider is not None:
        provided = entity_meta_provider(entity_id)
        if isinstance(provided, Mapping):
            meta = provided
    slot: dict[str, Any] = {
        "entity_id": entity_id,
        "entity_name": text_or_none(meta.get("name")),
        "mode": mode,
        "attribute": attribute,
        "value": None,
        "unit": None,
        "available": False,
        "last_changed": None,
        "severity": None,
    }
    state = state_provider(entity_id)
    if state is None:
        slot["severity"] = evaluate_entity(state=None)
        return slot
    slot["available"] = state.state not in UNAVAILABLE_STATES
    attributes = getattr(state, "attributes", None)
    unit = attributes.get("unit_of_measurement") if isinstance(attributes, Mapping) else None
    slot["unit"] = text_or_none(unit) if isinstance(unit, str) else None
    if mode == "state":
        slot["value"] = scalarize(state.state)
    elif mode == "attribute" and attribute:
        slot["value"] = scalarize((getattr(state, "attributes", None) or {}).get(attribute))
    # name_only: value stays None; the card renders the entity name instead.
    slot["last_changed"] = iso_timestamp(getattr(state, "last_changed", None))
    slot["severity"] = evaluate_entity(
        state=state.state,
        domain=meta.get("domain"),
        device_class=meta.get("device_class"),
        rules=severity_rules,
        custom_level=custom_severity,
    )
    return slot


def project_device(
    record: DeviceRecord,
    device_name_provider: DeviceNameProvider,
    state_provider: StateProvider,
    can_read: CanRead,
    entity_meta_provider: EntityMetaProvider | None = None,
    severity_rules: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Project one device subentry with its rep entity and readable labels.

    Device severity = the worst projected slot severity (docs/02 §6 套用地點);
    ``None`` when no slot survived permission filtering.
    """
    device_info = device_name_provider(record.device_id) or {}
    labels: list[dict[str, Any]] = []
    for label in record.labels:
        slot = project_entity(
            label.entity_id,
            label.mode,
            label.attribute,
            state_provider,
            can_read,
            entity_meta_provider,
            severity_rules,
            label.severity,
        )
        if slot is not None:
            labels.append(slot)
    rep = project_entity(
        record.rep_entity,
        record.rep_mode,
        record.rep_attribute,
        state_provider,
        can_read,
        entity_meta_provider,
        severity_rules,
        None,  # the rep entity follows type rules; custom levels are label-only
    )
    device: dict[str, Any] = {
        "subentry_id": record.subentry_id,
        "name": text_or_none(record.name or record.title, SNAPSHOT_TEXT_MAX_CHARS),
        "device_id": record.device_id,
        "device_name": text_or_none(device_info.get("name")),
        "manufacturer": text_or_none(device_info.get("manufacturer")),
        "model": text_or_none(device_info.get("model")),
        "rep": rep,
        "labels": labels,
    }
    device["severity"] = aggregate_device_level(
        [
            *(slot["severity"] for slot in labels),
            rep["severity"] if rep is not None else None,
        ]
    )
    return device


def count_devices(devices: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Count projected devices, labels, unique entities, and severities."""
    device_list = list(devices)
    labels_total = 0
    entity_ids: set[str] = set()
    for device in device_list:
        slots = [device.get("rep"), *(device.get("labels") or ())]
        labels_total += len(device.get("labels") or ())
        for slot in slots:
            if isinstance(slot, Mapping) and slot.get("entity_id"):
                entity_ids.add(slot["entity_id"])
    return {
        "devices": len(device_list),
        "labels": labels_total,
        "entities": len(entity_ids),
        "severity": count_severities(device_list),
    }


def build_snapshot(
    centers: Sequence[CenterInput],
    *,
    device_name_provider: DeviceNameProvider,
    state_provider: StateProvider,
    can_read: CanRead,
    entity_meta_provider: EntityMetaProvider | None = None,
    now: datetime | None = None,
    entry_id: str | None = None,
    device_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Build the bounded snapshot payload (docs/03 §3.4).

    ``entry_id`` and ``device_ids`` only NARROW the projection; they never
    widen it. Centers are emitted in sorted entry_id order for determinism.
    Totals sum the per-center counts; ``entities`` is unique within each
    center (an entity monitored by two centers counts once per center).
    Severity is evaluated per center with that center's own ordered rules.
    """
    generated_at = iso_timestamp(now or datetime.now(UTC))
    allowed_device_ids = (
        {str(item) for item in device_ids} if device_ids is not None else None
    )
    out_centers: list[dict[str, Any]] = []
    totals: dict[str, Any] = {
        "devices": 0,
        "labels": 0,
        "entities": 0,
        "invalid": 0,
        "severity": {level: 0 for level in SEVERITY_LEVELS},
    }
    for cid, title, devices, invalid, rules, display_order in sorted(
        centers, key=lambda item: item[0]
    ):
        if entry_id is not None and cid != entry_id:
            continue
        # Arrange-mode order (docs/02 §8): listed subentry ids first in the
        # given order; ids absent from the order keep their stable relative
        # position after them; unknown order entries are ignored. The sort is
        # stable, so unlisted devices never reorder among themselves.
        records = list(devices)
        if display_order:
            rank = {
                subentry_id: index
                for index, subentry_id in enumerate(display_order)
                if isinstance(subentry_id, str)
            }
            records.sort(
                key=lambda record: rank.get(record.subentry_id, len(rank))
            )
        projected_devices = [
            project_device(
                record,
                device_name_provider,
                state_provider,
                can_read,
                entity_meta_provider,
                rules,
            )
            for record in records
            if allowed_device_ids is None or record.device_id in allowed_device_ids
        ]
        counts = count_devices(projected_devices)
        counts["invalid"] = len(invalid)
        for key in ("devices", "labels", "entities"):
            totals[key] += counts[key]
        totals["invalid"] += counts["invalid"]
        for level, count in counts["severity"].items():
            totals["severity"][level] += count
        out_centers.append(
            {
                "entry_id": cid,
                "title": text_or_none(title),
                "counts": counts,
                "devices": projected_devices,
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "centers": out_centers,
        "totals": totals,
    }