"""Tests for NexBlue binary sensors."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.binary_sensor import (
    BINARY_SENSOR_TYPES,
    NexBlueBinarySensor,
    async_setup_entry,
)
from custom_components.nexblue_hass.const import CONF_ENABLE_DIAGNOSTICS, DOMAIN

from .const import MOCK_CONFIG

pytestmark = pytest.mark.asyncio


async def _setup_coordinator(hass, config_entry, data) -> NexBlueDataUpdateCoordinator:
    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=AsyncMock(),
        enable_diagnostics=True,
    )
    coordinator.data = data
    hass.data.setdefault(DOMAIN, {})[config_entry.entry_id] = coordinator
    return coordinator


async def test_binary_sensor_entity_states(hass):
    """Verify binary sensor values for a charger."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, CONF_ENABLE_DIAGNOSTICS: True},
        entry_id="binary-test",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB777",
        "model": "Edge",
        "firmware_version": "1.0",
        "status": {
            "charging_state": 2,
            "is_lock": True,
            "is_disable": False,
        },
    }

    await _setup_coordinator(hass, config_entry, data={"chargers": [charger_data]})

    added_entities = []

    def _capture(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, config_entry, _capture)
    assert len(added_entities) == len(BINARY_SENSOR_TYPES)

    states = {entity.entity_description.key: entity.is_on for entity in added_entities}
    assert states["charging"] is True
    assert states["vehicle_connected"] is True
    assert states["error"] is False
    assert states["locked"] is True
    assert states["disabled"] is False

    for entity in added_entities:
        device_info = entity.device_info
        assert device_info["identifiers"]
        assert device_info["manufacturer"] == "NexBlue"


async def test_binary_sensor_handles_missing_data(hass):
    """Ensure sensors handle missing charger data gracefully."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, CONF_ENABLE_DIAGNOSTICS: True},
        entry_id="binary-missing",
    )
    config_entry.add_to_hass(hass)

    await _setup_coordinator(hass, config_entry, data={"chargers": []})

    added_entities = []

    def _capture(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, config_entry, _capture)
    assert not added_entities


async def test_binary_sensor_respects_diagnostics_option(hass):
    """Diagnostic binary sensors should be skipped when disabled."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, CONF_ENABLE_DIAGNOSTICS: True},
        options={CONF_ENABLE_DIAGNOSTICS: False},
        entry_id="binary-no-diag",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB666",
        "status": {"charging_state": 0},
    }

    await _setup_coordinator(hass, config_entry, data={"chargers": [charger_data]})

    added_entities = []

    def _capture(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, config_entry, _capture)
    assert added_entities
    assert all(entity.entity_description.entity_category is None for entity in added_entities)


async def test_binary_sensor_is_off_without_charger_data(hass):
    """Fallback to False when no charger information is present."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="binary-empty",
    )
    config_entry.add_to_hass(hass)

    coordinator = await _setup_coordinator(hass, config_entry, data={"chargers": []})

    entity = NexBlueBinarySensor(
        coordinator=coordinator,
        config_entry=config_entry,
        charger_serial="NB000",
        description=BINARY_SENSOR_TYPES[0],
    )

    assert entity.is_on is False