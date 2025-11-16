"""Test NexBlue switch."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.switch import SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.const import ATTR_ENTITY_ID
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.const import (
    BINARY_SENSOR,
    DOMAIN,
    NUMBER,
    SENSOR,
    SWITCH,
)
from custom_components.nexblue_hass.switch import NexBlueChargingSwitch

from .const import MOCK_CONFIG


pytestmark = pytest.mark.asyncio


async def _create_coordinator(hass, config_entry, data):
    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=AsyncMock(),
        enable_diagnostics=True,
    )
    coordinator.data = data
    return coordinator


async def test_switch_services(hass):
    """Test switch services."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        options={
            SWITCH: True,
            BINARY_SENSOR: False,
            SENSOR: False,
            NUMBER: False,
        },
        entry_id="test",
    )
    config_entry.add_to_hass(hass)

    mock_data = {
        "chargers": [
            {
                "serial_number": "NB123456",
                "model": "Edge",
                "status": {"charging_state": 0},
            }
        ]
    }

    with (
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_get_data",
            AsyncMock(return_value=mock_data),
        ),
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_start_charging",
            AsyncMock(return_value=True),
        ) as mock_start,
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_stop_charging",
            AsyncMock(return_value=True),
        ) as mock_stop,
        patch("asyncio.sleep", AsyncMock(return_value=None)),
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        entity_id = f"{SWITCH}.nexblue_nb123456_charging"
        assert hass.states.get(entity_id)

        await hass.services.async_call(
            SWITCH,
            SERVICE_TURN_ON,
            service_data={ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
        assert mock_start.await_count == 1
        await hass.services.async_call(
            SWITCH,
            SERVICE_TURN_OFF,
            service_data={ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
        assert mock_stop.await_count == 1


async def test_switch_state_tracking(hass):
    """Exercise switch state logic across transitions."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="state")
    config_entry.add_to_hass(hass)

    coordinator = await _create_coordinator(
        hass,
        config_entry,
        data={
            "chargers": [
                {
                    "serial_number": "NB1",
                    "status": {"charging_state": 5},
                }
            ]
        },
    )

    switch = NexBlueChargingSwitch(coordinator, config_entry, "NB1")
    assert switch.is_on is True

    coordinator.data["chargers"][0]["status"]["charging_state"] = 6
    switch._last_command = "turn_on"
    switch._command_timestamp = asyncio.get_event_loop().time()
    assert switch.is_on is True

    coordinator.data["chargers"][0]["status"]["charging_state"] = 0
    assert switch.is_on is False

    switch._last_command = "turn_off"
    switch._command_timestamp = asyncio.get_event_loop().time()
    coordinator.data["chargers"][0]["status"]["charging_state"] = 6
    assert switch.is_on is False

    switch._command_timestamp -= 11
    assert switch.is_on is True

    switch._last_command = None
    coordinator.data["chargers"][0]["status"]["charging_state"] = 7
    assert switch.is_on is True

    coordinator.data = {}
    assert switch.is_on is False
