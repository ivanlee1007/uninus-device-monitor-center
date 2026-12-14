"""Per-entry runtime projection of the configured device subentries."""

from __future__ import annotations

import logging
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import SUBENTRY_TYPE_DEVICE
from .records import DeviceRecord, RecordError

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
        for listener in list(self._listeners):
            listener()

    def subscribe(self, callback: StateUpdateCallback) -> Callable[[], None]:
        """Register a state-push callback; returns its unsubscribe."""
        self._listeners.append(callback)

        def unsubscribe() -> None:
            if callback in self._listeners:
                self._listeners.remove(callback)

        return unsubscribe