"""Tests for NexBlue sensors."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.const import CONF_ENABLE_DIAGNOSTICS, DOMAIN
from custom_components.nexblue_hass.sensor import (
    SENSOR_TYPES,
    _get_indexed_status_value,
    _get_last_session,
    _get_last_session_datetime,
    _get_last_session_duration_minutes,
    _get_last_session_value,
    async_setup_entry,
)

from .const import MOCK_CONFIG

pytestmark = pytest.mark.asyncio


async def _setup_coordinator(hass, config_entry, data) -> NexBlueDataUpdateCoordinator:
    """Create a coordinator loaded with test data."""
    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=AsyncMock(),
        enable_diagnostics=True,
    )
    coordinator.data = data
    hass.data.setdefault(DOMAIN, {})[config_entry.entry_id] = coordinator
    return coordinator


async def test_sensor_setup_creates_entities(hass):
    """Ensure sensor setup creates expected entities and values."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, CONF_ENABLE_DIAGNOSTICS: True},
        entry_id="sensor-test",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB999", 
        "model": "Edge",
        "firmware_version": "1.0",
        "status": {
            "charging_state": 2,
            "power": 7.2,
            "energy": 5.5,
            "lifetime_energy": 102.5,
            "current_limit": 16,
            "network_status": 2,
            "voltage_list": [230, 231, 232],
            "current_list": [10, 11, 12],
            "circuit_fuse": 20,
            "cable_current": 18,
            "plug_and_charging": 1,
            "force_single": 0,
            "brightness": 50,
            "uk_reg": True,
        },
        "last_session": {
            "duration": 120,
            "consumption": 4.1,
            "end_timestamp": 1_700_000_000,
            "stop_reason": "Complete",
        },
    }

    coordinator = await _setup_coordinator(
        hass,
        config_entry,
        data={"chargers": [charger_data]},
    )

    added_entities = []

    def _capture(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, config_entry, _capture)
    assert added_entities, "Sensors should be created for charger"
    assert len(added_entities) == len(SENSOR_TYPES)

    charging_state = next(
        entity for entity in added_entities if entity.entity_description.key == "charging_state"
    )
    assert charging_state.native_value == "Charging"

    last_session_duration = next(
        entity for entity in added_entities if entity.entity_description.key == "last_session_duration"
    )
    assert last_session_duration.native_value == 2.0

    last_session_end = next(
        entity for entity in added_entities if entity.entity_description.key == "last_session_end"
    )
    assert last_session_end.native_value == datetime.fromtimestamp(
        1_700_000_000, tz=timezone.utc
    )

    voltage_l2 = next(
        entity for entity in added_entities if entity.entity_description.key == "voltage_phase_l2"
    )
    assert voltage_l2.native_value == 231

    for entity in added_entities:
        device_info = entity.device_info
        assert device_info["identifiers"]
        assert device_info["manufacturer"] == "NexBlue"
        assert device_info["model"] == "Edge"

    assert coordinator.data["chargers"][0]["last_session"]["stop_reason"] == "Complete"

    coordinator.data = {}
    assert all(entity.native_value is None for entity in added_entities)


async def test_sensor_setup_respects_diagnostics_option(hass):
    """Ensure diagnostic sensors are skipped when option is disabled."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, CONF_ENABLE_DIAGNOSTICS: True},
        options={CONF_ENABLE_DIAGNOSTICS: False},
        entry_id="sensor-no-diag",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB888",
        "status": {"charging_state": 0},
    }

    await _setup_coordinator(hass, config_entry, data={"chargers": [charger_data]})

    added_entities = []

    def _capture(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, config_entry, _capture)
    assert added_entities
    assert all(
        entity.entity_description.entity_category is None for entity in added_entities
    )


async def test_sensor_helpers_handle_invalid_data():
    """Cover helper functions when source data is incomplete."""
    data = {"status": {"voltage_list": [230]}, "last_session": {}}
    assert _get_indexed_status_value(data, "voltage_list", 1) is None
    assert _get_indexed_status_value({"status": {"voltage_list": [222]}}, "voltage_list", 0) == 222
    assert _get_last_session_value(data, "missing") is None
    assert _get_last_session_duration_minutes(data) is None
    bad_timestamp_data = {"last_session": {"end_timestamp": 10**20}}
    assert _get_last_session_datetime(bad_timestamp_data, "end_timestamp") is None
    assert _get_last_session({"last_session": []}) == {}
    assert _get_last_session_datetime({"last_session": {}}, "end_timestamp") is None
