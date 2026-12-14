"""Summary sensor: configured-device counts for one monitoring center."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SCHEMA_VERSION, SUMMARY_UNIQUE_SUFFIX
from .runtime import CenterRuntime


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the summary sensor for a monitoring center entry."""
    runtime: CenterRuntime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CenterSummarySensor(entry, runtime)])


class CenterSummarySensor(SensorEntity):
    """Configured-device counts; a projection, never a second evaluator."""

    _attr_translation_key = "summary"
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:view-dashboard"

    def __init__(self, entry: ConfigEntry, runtime: CenterRuntime) -> None:
        """Initialize the summary sensor."""
        self._entry = entry
        self._runtime = runtime
        self._attr_unique_id = f"{entry.entry_id}_{SUMMARY_UNIQUE_SUFFIX}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="UNiNUS",
            model="Device Monitoring Center",
        )

    @property
    def native_value(self) -> int:
        return self._runtime.devices_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        runtime = self._runtime
        entities: set[str] = set()
        labels_total = 0
        for record in runtime.devices.values():
            entities.update(record.monitored_entity_ids)
            labels_total += len(record.labels)
        return {
            "schema_version": SCHEMA_VERSION,
            "devices_total": runtime.devices_count,
            "devices_invalid_total": len(runtime.invalid_records),
            "invalid_reasons": {
                item["subentry_id"]: item["reason"] for item in runtime.invalid_records
            },
            "labels_total": labels_total,
            "monitored_entities_total": len(entities),
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._runtime.subscribe(self.async_write_ha_state))