"""Tests for NexBlue number entities."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.const import DOMAIN
from custom_components.nexblue_hass.number import (
    NexBlueCurrentLimitNumber,
    async_setup_entry,
)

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


async def test_number_setup_and_properties(hass):
    """Validate number entity attributes and value reporting."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="number-test",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB555",
        "model": "Edge",
        "firmware_version": "2.0",
        "status": {"current_limit": 25},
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
    assert len(added_entities) == 1

    entity = added_entities[0]
    assert isinstance(entity, NexBlueCurrentLimitNumber)
    assert entity.native_value == 25

    device_info = entity.device_info
    assert device_info["model"] == "Edge"
    assert device_info["sw_version"] == "2.0"

    coordinator.data = {"chargers": []}
    assert entity.native_value is None


async def test_number_set_value_triggers_api(hass):
    """Ensure setting a new current limit calls the API and refreshes data."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="number-set",
    )
    config_entry.add_to_hass(hass)

    charger_data = {
        "serial_number": "NB444",
        "status": {"current_limit": 16},
    }

    coordinator = await _setup_coordinator(
        hass,
        config_entry,
        data={"chargers": [charger_data]},
    )
    coordinator.api.async_set_current_limit = AsyncMock(return_value=True)
    coordinator.async_request_refresh = AsyncMock(return_value=None)

    number_entity = NexBlueCurrentLimitNumber(
        coordinator=coordinator,
        config_entry=config_entry,
        charger_serial="NB444",
    )

    with patch("custom_components.nexblue_hass.number.asyncio.sleep", AsyncMock(return_value=None)):
        await number_entity.async_set_native_value(20)

    coordinator.api.async_set_current_limit.assert_awaited_once_with("NB444", 20)
    coordinator.async_request_refresh.assert_awaited_once()
