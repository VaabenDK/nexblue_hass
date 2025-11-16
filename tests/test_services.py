"""Tests for NexBlue integration services."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.const import (
    DOMAIN,
    SERVICE_DELETE_SCHEDULE,
    SERVICE_REFRESH_SESSIONS,
    SERVICE_SET_CURRENT_LIMIT,
    SERVICE_SET_SCHEDULE_MODE,
    SERVICE_UPDATE_SCHEDULE,
)

from .const import MOCK_CONFIG

pytestmark = pytest.mark.asyncio


async def _setup_entry(hass, bypass_get_data):
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="service")
    config_entry.add_to_hass(hass)
    bypass_get_data.return_value = {
        "chargers": [
            {
                "serial_number": "NB123",
                "model": "Edge",
                "firmware_version": "3.0",
                "status": {"current_limit": 16},
                "last_session": {"end_timestamp": dt_util.utcnow().timestamp()},
            }
        ]
    }
    return config_entry


async def test_registered_services_handle_calls(hass, bypass_get_data):
    """Exercise all service handlers for success and error paths."""
    config_entry = await _setup_entry(hass, bypass_get_data)

    with (
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_set_current_limit",
            AsyncMock(return_value=True),
        ) as mock_set_limit,
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_update_schedule_item",
            AsyncMock(return_value=True),
        ) as mock_update_schedule,
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_delete_schedule_item",
            AsyncMock(return_value=True),
        ) as mock_delete_schedule,
        patch(
            "custom_components.nexblue_hass.NexBlueApiClient.async_set_schedule_mode",
            AsyncMock(return_value=True),
        ) as mock_set_mode,
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        coordinator: NexBlueDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
        coordinator.async_request_refresh = AsyncMock(return_value=None)

        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_CURRENT_LIMIT,
            {"serial_number": "NB123", "current_limit": 20},
            blocking=True,
        )
        mock_set_limit.assert_awaited_with("NB123", 20)
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()
        mock_set_limit.reset_mock()

        mock_set_limit.return_value = False
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_CURRENT_LIMIT,
                {"serial_number": "NB123", "current_limit": 22},
                blocking=True,
            )
        mock_set_limit.return_value = True
        mock_set_limit.reset_mock()

        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_CURRENT_LIMIT,
                {"serial_number": "UNKNOWN", "current_limit": 18},
                blocking=True,
            )

        await hass.services.async_call(
            DOMAIN,
            SERVICE_UPDATE_SCHEDULE,
            {
                "serial_number": "NB123",
                "schedule_mode": "schedule_charge",
                "schedule_index": 0,
                "start_hour": 1,
                "start_minute": 0,
                "stop_hour": 2,
                "stop_minute": 0,
                "repeat_days": [1, 2],
                "enabled": True,
            },
            blocking=True,
        )
        mock_update_schedule.assert_awaited_with(
            "NB123",
            2,
            {
                "start_hour": 1,
                "start_minute": 0,
                "stop_hour": 2,
                "stop_minute": 0,
                "repeat_days": [1, 2],
                "enabled": True,
            },
            0,
        )
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()

        mock_update_schedule.return_value = False
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_UPDATE_SCHEDULE,
                {
                    "serial_number": "NB123",
                    "schedule_mode": "schedule_charge",
                    "schedule_index": 0,
                    "start_hour": 1,
                    "start_minute": 0,
                    "stop_hour": 2,
                    "stop_minute": 0,
                    "repeat_days": [],
                    "enabled": False,
                },
                blocking=True,
            )

        await hass.services.async_call(
            DOMAIN,
            SERVICE_DELETE_SCHEDULE,
            {
                "serial_number": "NB123",
                "schedule_mode": "schedule_charge",
                "schedule_index": 1,
            },
            blocking=True,
        )
        mock_delete_schedule.assert_awaited_with("NB123", 2, 1)
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()

        mock_delete_schedule.return_value = False
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_DELETE_SCHEDULE,
                {
                    "serial_number": "NB123",
                    "schedule_mode": "schedule_charge",
                    "schedule_index": 2,
                },
                blocking=True,
            )

        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_SCHEDULE_MODE,
            {
                "serial_number": "NB123",
                "schedule_mode": "schedule_charge",
            },
            blocking=True,
        )
        mock_set_mode.assert_awaited_with("NB123", 2)
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()

        mock_set_mode.return_value = False
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_SCHEDULE_MODE,
                {
                    "serial_number": "NB123",
                    "schedule_mode": "schedule_charge",
                },
                blocking=True,
            )

        with patch.object(
            coordinator,
            "schedule_sessions_refresh",
            wraps=coordinator.schedule_sessions_refresh,
        ) as mock_schedule:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_REFRESH_SESSIONS,
                {"serial_number": "NB123"},
                blocking=True,
            )
            mock_schedule.assert_called_once()

            await hass.services.async_call(
                DOMAIN,
                SERVICE_REFRESH_SESSIONS,
                {},
                blocking=True,
            )
            assert mock_schedule.call_count == 2
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()

        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_REFRESH_SESSIONS,
                {"serial_number": "UNKNOWN"},
                blocking=True,
            )

        stored = hass.data[DOMAIN].pop(config_entry.entry_id)
        try:
            with pytest.raises(HomeAssistantError):
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_REFRESH_SESSIONS,
                    {},
                    blocking=True,
                )
        finally:
            hass.data.setdefault(DOMAIN, {})[config_entry.entry_id] = stored

        extra_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="service-2")
        extra_entry.add_to_hass(hass)
        extra_coordinator = NexBlueDataUpdateCoordinator(
            hass,
            entry=extra_entry,
            client=AsyncMock(),
            enable_diagnostics=True,
        )
        extra_coordinator.data = {
            "chargers": [
                {"serial_number": "NB123"},
            ]
        }
        extra_coordinator.async_request_refresh = AsyncMock(return_value=None)
        hass.data[DOMAIN][extra_entry.entry_id] = extra_coordinator

        coordinator.async_request_refresh.reset_mock()
        extra_coordinator.async_request_refresh.reset_mock()
        mock_set_limit.reset_mock()

        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_CURRENT_LIMIT,
            {"serial_number": "NB123", "current_limit": 24},
            blocking=True,
        )
        assert mock_set_limit.await_count == 1
        coordinator.async_request_refresh.assert_awaited()
        coordinator.async_request_refresh.reset_mock()
        extra_coordinator.async_request_refresh.assert_not_called()
        extra_coordinator.async_request_refresh.reset_mock()

        await hass.services.async_call(
            DOMAIN,
            SERVICE_REFRESH_SESSIONS,
            {"serial_number": "NB123"},
            blocking=True,
        )
        assert coordinator.async_request_refresh.await_count >= 1
        extra_coordinator.async_request_refresh.assert_awaited()
        hass.data[DOMAIN].pop(extra_entry.entry_id)
