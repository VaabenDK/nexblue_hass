"""Number platform for NexBlue EV Chargers."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import NexBlueEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up NexBlue current limit numbers based on config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[NexBlueCurrentLimitNumber] = []
    if "chargers" in coordinator.data:
        for charger in coordinator.data["chargers"]:
            serial_number = charger["serial_number"]
            entities.append(
                NexBlueCurrentLimitNumber(
                    coordinator=coordinator,
                    config_entry=entry,
                    charger_serial=serial_number,
                )
            )

    if entities:
        async_add_entities(entities)


class NexBlueCurrentLimitNumber(NexBlueEntity, NumberEntity):
    """Number entity to manage current limit for NexBlue chargers."""

    _attr_native_min_value = 6
    _attr_native_max_value = 32
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, config_entry, charger_serial: str) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, config_entry)
        self._charger_serial = charger_serial
        self._attr_unique_id = f"{config_entry.entry_id}_{charger_serial}_current_limit"
        self._attr_name = f"NexBlue {charger_serial} Current Limit"

    def _get_charger_data(self) -> dict[str, Any]:
        for charger in self.coordinator.data.get("chargers", []):
            if charger.get("serial_number") == self._charger_serial:
                return charger
        return {}

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information about this NexBlue charger."""
        charger_data = self._get_charger_data()
        return DeviceInfo(
            identifiers={(DOMAIN, self._charger_serial)},
            name=f"NexBlue {self._charger_serial}",
            manufacturer="NexBlue",
            model=charger_data.get("model", "EV Charger"),
            sw_version=charger_data.get("firmware_version"),
        )

    @property
    def native_value(self) -> float | None:
        """Return the current limit reported by the charger."""
        status = self._get_charger_data().get("status", {})
        return status.get("current_limit")

    async def async_set_native_value(self, value: float) -> None:
        """Set a new current limit on the charger."""
        await self.coordinator.api.async_set_current_limit(
            self._charger_serial, int(value)
        )
        await asyncio.sleep(1)
        await self.coordinator.async_request_refresh()
