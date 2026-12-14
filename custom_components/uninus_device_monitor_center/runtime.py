"""Per-entry runtime projection of the configured device subentries."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .alert_rules import validate_alert_rules
from .const import (
    CONF_ALERT_RULES,
    CONF_DISPLAY_ORDER,
    CONF_SEVERITY_RULES,
    SUBENTRY_TYPE_DEVICE,
)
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
        self._listeners: list[StateUpdateCallback] = []
        self.rebuild()

    @property
    def devices_count(self) -> int:
        return len(self.devices)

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