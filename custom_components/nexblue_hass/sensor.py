"""Sensor platform for NexBlue EV Chargers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import CONF_ENABLE_DIAGNOSTICS, DOMAIN
from .entity import NexBlueEntity


@dataclass
class NexBlueSensorEntityDescription(SensorEntityDescription):
    """Class describing NexBlue sensor entities."""

    value_fn: callable[[dict], StateType] = None


# Mapping of charging state values to human-readable strings
CHARGING_STATE_MAP = {
    0: "Idle",
    1: "Connected",
    2: "Charging",
    3: "Finished",
    4: "Error",
    5: "Load Balancing",
    6: "Delayed",
    7: "EV Waiting",
}

ACCESS_LEVEL_MAP = {
    0: "Authorized Users Only",
    1: "No Restrictions",
}

PHASE_MODE_MAP = {
    0: "Three Phase",
    1: "Single Phase",
}

SENSOR_TYPES: tuple[NexBlueSensorEntityDescription, ...] = (
    NexBlueSensorEntityDescription(
        key="charging_state",
        name="Charging State",
        icon="mdi:ev-station",
        value_fn=lambda data: CHARGING_STATE_MAP.get(
            data.get("status", {}).get("charging_state"), "Unknown"
        ),
    ),
    NexBlueSensorEntityDescription(
        key="power",
        name="Power",
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:flash",
        value_fn=lambda data: data.get("status", {}).get("power"),
    ),
    NexBlueSensorEntityDescription(
        key="energy_session",
        name="Energy (Session)",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:lightning-bolt",
        value_fn=lambda data: data.get("status", {}).get("energy"),
    ),
    NexBlueSensorEntityDescription(
        key="energy_total",
        name="Energy (Total)",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:lightning-bolt-circle",
        value_fn=lambda data: data.get("status", {}).get("lifetime_energy"),
    ),
    NexBlueSensorEntityDescription(
        key="current_limit",
        name="Current Limit",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:current-ac",
        value_fn=lambda data: data.get("status", {}).get("current_limit"),
    ),
    NexBlueSensorEntityDescription(
        key="network_status",
        name="Network Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:wifi",
        value_fn=lambda data: {0: "None", 1: "WiFi", 2: "LTE"}.get(
            data.get("status", {}).get("network_status"), "Unknown"
        ),
    ),
    NexBlueSensorEntityDescription(
        key="circuit_fuse",
        name="Circuit Fuse",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:fuse",
        value_fn=lambda data: data.get("status", {}).get("circuit_fuse"),
    ),
    NexBlueSensorEntityDescription(
        key="cable_current_limit",
        name="Cable Current Limit",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:current-ac",
        value_fn=lambda data: data.get("status", {}).get("cable_current"),
    ),
    NexBlueSensorEntityDescription(
        key="voltage_phase_l1",
        name="Voltage L1",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:sine-wave",
        value_fn=lambda data: _get_indexed_status_value(data, "voltage_list", 0),
    ),
    NexBlueSensorEntityDescription(
        key="voltage_phase_l2",
        name="Voltage L2",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:sine-wave",
        value_fn=lambda data: _get_indexed_status_value(data, "voltage_list", 1),
    ),
    NexBlueSensorEntityDescription(
        key="voltage_phase_l3",
        name="Voltage L3",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:sine-wave",
        value_fn=lambda data: _get_indexed_status_value(data, "voltage_list", 2),
    ),
    NexBlueSensorEntityDescription(
        key="current_phase_l1",
        name="Current L1",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:current-ac",
        value_fn=lambda data: _get_indexed_status_value(data, "current_list", 0),
    ),
    NexBlueSensorEntityDescription(
        key="current_phase_l2",
        name="Current L2",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:current-ac",
        value_fn=lambda data: _get_indexed_status_value(data, "current_list", 1),
    ),
    NexBlueSensorEntityDescription(
        key="current_phase_l3",
        name="Current L3",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:current-ac",
        value_fn=lambda data: _get_indexed_status_value(data, "current_list", 2),
    ),
    NexBlueSensorEntityDescription(
        key="access_level",
        name="Access Level",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:account-lock",
        value_fn=lambda data: ACCESS_LEVEL_MAP.get(
            data.get("status", {}).get("plug_and_charging")
        ),
    ),
    NexBlueSensorEntityDescription(
        key="phase_mode",
        name="Phase Mode",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:alpha-p-circle-outline",
        value_fn=lambda data: PHASE_MODE_MAP.get(
            data.get("status", {}).get("force_single")
        ),
    ),
    NexBlueSensorEntityDescription(
        key="led_brightness",
        name="LED Brightness",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:brightness-6",
        value_fn=lambda data: data.get("status", {}).get("brightness"),
    ),
    NexBlueSensorEntityDescription(
        key="uk_regulation",
        name="UK Regulation Enabled",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:flag-variant",
        value_fn=lambda data: "Enabled"
        if data.get("status", {}).get("uk_reg")
        else "Disabled",
    ),
    NexBlueSensorEntityDescription(
        key="last_session_energy",
        name="Last Session Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:ev-plug-type2",
        value_fn=lambda data: _get_last_session_value(data, "consumption"),
    ),
    NexBlueSensorEntityDescription(
        key="last_session_duration",
        name="Last Session Duration",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-outline",
        value_fn=lambda data: _get_last_session_duration_minutes(data),
    ),
    NexBlueSensorEntityDescription(
        key="last_session_end",
        name="Last Session End",
        device_class=SensorDeviceClass.TIMESTAMP,
        icon="mdi:calendar-clock",
        value_fn=lambda data: _get_last_session_datetime(data, "end_timestamp"),
    ),
    NexBlueSensorEntityDescription(
        key="last_session_stop_reason",
        name="Last Session Stop Reason",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:stop-circle-outline",
        value_fn=lambda data: _get_last_session_value(data, "stop_reason"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up NexBlue sensors based on config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    diagnostics_enabled = entry.options.get(
        CONF_ENABLE_DIAGNOSTICS, entry.data.get(CONF_ENABLE_DIAGNOSTICS, True)
    )

    entities = []

    # Check if we have any chargers in the data
    if "chargers" in coordinator.data:
        for charger in coordinator.data["chargers"]:
            charger_serial = charger["serial_number"]
            for description in SENSOR_TYPES:
                if (
                    description.entity_category == EntityCategory.DIAGNOSTIC
                    and not diagnostics_enabled
                ):
                    continue
                entities.append(
                    NexBlueSensor(
                        coordinator=coordinator,
                        config_entry=entry,
                        charger_serial=charger_serial,
                        description=description,
                    )
                )

    if entities:
        async_add_entities(entities)


class NexBlueSensor(NexBlueEntity, SensorEntity):
    """NexBlue sensor class."""

    def __init__(self, coordinator, config_entry, charger_serial, description):
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._charger_serial = charger_serial
        self._attr_unique_id = (
            f"{config_entry.entry_id}_{charger_serial}_{description.key}"
        )
        charger_name = self._get_charger_name()
        self._attr_name = f"{charger_name} {description.name}"

    def _get_charger_name(self) -> str:
        """Get the name of the charger."""
        # Just use the serial number for a cleaner name
        return f"NexBlue {self._charger_serial}"

    def _get_charger_data(self) -> dict[str, Any]:
        """Get the data for this specific charger."""
        for charger in self.coordinator.data.get("chargers", []):
            if charger.get("serial_number") == self._charger_serial:
                return charger
        return {}

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information about this NexBlue charger."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._charger_serial)},
            name=f"{self._get_charger_name()}",
            manufacturer="NexBlue",
            model=self._get_charger_data().get("model", "EV Charger"),
            sw_version=self._get_charger_data().get("firmware_version"),
        )

    @property
    def native_value(self) -> StateType:
        """Return the state of the sensor."""
        charger_data = self._get_charger_data()
        if not charger_data:
            return None

        if self.entity_description.value_fn:
            return self.entity_description.value_fn(charger_data)


def _get_indexed_status_value(data: dict[str, Any], key: str, index: int):
    values = data.get("status", {}).get(key)
    if isinstance(values, list) and len(values) > index:
        return values[index]
    return None


def _get_last_session(data: dict[str, Any]) -> dict[str, Any]:
    last_session = data.get("last_session")
    if isinstance(last_session, dict):
        return last_session
    return {}


def _get_last_session_value(data: dict[str, Any], key: str):
    return _get_last_session(data).get(key)


def _get_last_session_duration_minutes(data: dict[str, Any]) -> StateType:
    duration_seconds = _get_last_session(data).get("duration")
    if duration_seconds is None:
        return None
    return round(duration_seconds / 60, 2)


def _get_last_session_datetime(data: dict[str, Any], key: str) -> StateType:
    timestamp = _get_last_session(data).get(key)
    if not timestamp:
        return None
    try:
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    except (OSError, OverflowError, ValueError):
        return None
