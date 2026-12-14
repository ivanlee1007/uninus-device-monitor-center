"""Per-entry runtime projection of the configured device subentries."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .alert_rules import validate_alert_rules
from .audit_store import AuditRing, append_audit_line, compact_audit_file, load_audit_file
from .const import (
    CONF_ALERT_RULES,
    CONF_AUDIT_RETENTION_DAYS,
    CONF_DISPLAY_ORDER,
    CONF_GROUPS,
    CONF_SEVERITY_RULES,
    DEFAULT_AUDIT_RETENTION_DAYS,
    DOMAIN,
    MAX_AUDIT_RETENTION_DAYS,
    MIN_AUDIT_RETENTION_DAYS,
    SUBENTRY_TYPE_DEVICE,
)
from .groups import validate_groups
from .records import DeviceRecord, RecordError
from .severity_rules import validate_severity_rules

_LOGGER = logging.getLogger(__name__)

StateUpdateCallback = Callable[[], None]


class CenterRuntime:
    """In-place projection of device subentries for one config entry.

    Subentry mutations fire the entry's update listeners; the listener
    rebuilds this projection and pushes state to subscribers (the summary
    sensor). The entry-level sensor needs no entry reload for this.
    Malformed subentries are quarantined into ``invalid_records`` and
    never break the rest of the center.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.devices: dict[str, DeviceRecord] = {}
        self.invalid_records: list[dict[str, str]] = []
        self.severity_rules: list[dict[str, Any]] = []
        self.alert_rules: list[dict[str, Any]] = []
        self.alert_engine: Any = None  # set by async_setup_entry (M5)
        self.display_order: list[str] = []
        # M6: groups (id → {name}) + audit ledger. The ring loads from disk
        # once at setup (audit_load); rebuild() never reloads it so records
        # appended since the last flush survive option/subentry edits.
        self.groups: dict[str, dict[str, Any]] = {}
        self.audit_retention_days: int = DEFAULT_AUDIT_RETENTION_DAYS
        self.audit_ring = AuditRing()
        self.audit_corrupt = 0
        self._listeners: list[StateUpdateCallback] = []
        self.rebuild()

    @property
    def devices_count(self) -> int:
        return len(self.devices)

    @property
    def audit_path(self) -> str:
        """JSONL ledger location (kept beside HA's own .storage data)."""
        return os.path.join(
            self.hass.config.path(".storage"),
            f"{DOMAIN}.audit_{self.entry.entry_id}.jsonl",
        )

    def audit_load(self) -> None:
        """Load the ledger from disk; apply retention cleanup once.

        Synchronous by design — async_setup_entry calls it via executor.
        Corrupt lines are skipped-and-counted (never fatal); a retention
        purge rewrites the file atomically so the cleanup persists.
        """
        ring, corrupt, existed = load_audit_file(self.audit_path)
        self.audit_ring = ring
        self.audit_corrupt = corrupt
        if corrupt:
            _LOGGER.warning(
                "Audit ledger %s: skipped %d corrupt line(s)",
                self.audit_path,
                corrupt,
            )
        if existed and len(ring):
            before = len(ring.records)
            kept = ring.compact(self.audit_retention_days)
            dropped = before - len(kept)
            if dropped:
                try:
                    compact_audit_file(self.audit_path, kept)
                except OSError as err:
                    _LOGGER.warning("Audit retention compaction failed: %s", err)

    def audit_append(self, raw: dict[str, Any]) -> bool:
        """Append one record: in-memory ring first, file line second.

        A file error never breaks the engine — the ring keeps the record
        and the next compaction (cap overflow or restart) rewrites the
        file from the ring, healing any divergence.
        """
        try:
            record = self.audit_ring.append(raw)
        except RecordError as err:
            _LOGGER.warning("Audit record rejected (%s)", err.reason)
            return False
        try:
            append_audit_line(self.audit_path, record)
            if len(self.audit_ring) >= self.audit_ring.max_records:
                compact_audit_file(self.audit_path, self.audit_ring.records)
        except (OSError, ValueError) as err:
            _LOGGER.warning("Audit append failed (ring keeps the record): %s", err)
        return True

    def rebuild(self) -> None:
        """Re-read subentries and notify subscribers."""
        devices: dict[str, DeviceRecord] = {}
        invalid: list[dict[str, str]] = []
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_TYPE_DEVICE:
                continue
            try:
                devices[subentry.subentry_id] = DeviceRecord.from_subentry(
                    subentry.subentry_id, subentry.title, subentry.data
                )
            except RecordError as err:
                _LOGGER.warning(
                    "Quarantining invalid device subentry %s (%s)",
                    subentry.subentry_id,
                    err.reason,
                )
                invalid.append(
                    {"subentry_id": subentry.subentry_id, "reason": err.reason}
                )
        self.devices = devices
        self.invalid_records = invalid
        # Options carry the ordered global severity rules (M3). "Options
        # contain the key" semantics: absent key → no rules (docs/03 §2.1).
        # Options updates fire the entry's update listeners → rebuild re-reads
        # them, so rule changes reach the snapshot feed without a reload.
        try:
            self.severity_rules = validate_severity_rules(
                self.entry.options.get(CONF_SEVERITY_RULES)
            )
        except RecordError as err:
            _LOGGER.warning(
                "Invalid severity rules in entry options (%s); using no rules",
                err.reason,
            )
            self.severity_rules = []
        try:
            self.alert_rules = validate_alert_rules(
                self.entry.options.get(CONF_ALERT_RULES)
            )
        except RecordError as err:
            _LOGGER.warning(
                "Invalid alert rules in entry options (%s); using no rules",
                err.reason,
            )
            self.alert_rules = []
        # M6 groups (docs/03 §2.1): id → {name}; membership lives on the
        # subentries. Corrupt definitions degrade to "no groups".
        try:
            self.groups = validate_groups(self.entry.options.get(CONF_GROUPS))
        except RecordError as err:
            _LOGGER.warning(
                "Invalid groups in entry options (%s); using no groups",
                err.reason,
            )
            self.groups = {}
        # Audit retention window (days); malformed → default.
        raw_retention = self.entry.options.get(CONF_AUDIT_RETENTION_DAYS)
        try:
            retention = int(raw_retention)
        except (TypeError, ValueError):
            retention = DEFAULT_AUDIT_RETENTION_DAYS
        if not MIN_AUDIT_RETENTION_DAYS <= retention <= MAX_AUDIT_RETENTION_DAYS:
            retention = DEFAULT_AUDIT_RETENTION_DAYS
        self.audit_retention_days = retention
        # Arrange-mode order (M4): deduplicated clean ids, order preserved;
        # a malformed value degrades to "no explicit order" (stable default).
        raw_order = self.entry.options.get(CONF_DISPLAY_ORDER)
        order: list[str] = []
        if isinstance(raw_order, list):
            seen: set[str] = set()
            for item in raw_order:
                if isinstance(item, str) and item and item not in seen:
                    seen.add(item)
                    order.append(item)
        self.display_order = order
        for listener in list(self._listeners):
            listener()

    def subscribe(self, callback: StateUpdateCallback) -> Callable[[], None]:
        """Register a state-push callback; returns its unsubscribe."""
        self._listeners.append(callback)

        def unsubscribe() -> None:
            if callback in self._listeners:
                self._listeners.remove(callback)

        return unsubscribe