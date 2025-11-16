"""Test NexBlue setup process."""

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import (
    NexBlueDataUpdateCoordinator,
    async_reload_entry,
    async_unload_entry,
)
from custom_components.nexblue_hass.const import (
    DOMAIN,
    PLATFORMS,
)

from .const import MOCK_CONFIG


pytestmark = pytest.mark.asyncio


# We can pass fixtures as defined in conftest.py to tell pytest to use the fixture
# for a given test. We can also leverage fixtures and mocks that are available in
# Home Assistant using the pytest_homeassistant_custom_component plugin.
# Assertions allow you to verify that the return value of whatever is on the left
# side of the assertion matches with the right side.
async def test_setup_unload_and_reload_entry(hass, bypass_get_data):
    """Test entry lifecycle through Home Assistant config entries API."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    bypass_get_data.return_value = {"chargers": []}

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert DOMAIN in hass.data and config_entry.entry_id in hass.data[DOMAIN]
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    assert isinstance(coordinator, NexBlueDataUpdateCoordinator)

    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert DOMAIN in hass.data and config_entry.entry_id in hass.data[DOMAIN]
    reloaded_coordinator = hass.data[DOMAIN][config_entry.entry_id]
    assert isinstance(reloaded_coordinator, NexBlueDataUpdateCoordinator)
    assert reloaded_coordinator is not coordinator

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert DOMAIN not in hass.data or config_entry.entry_id not in hass.data[DOMAIN]


async def test_setup_entry_exception(hass, error_on_get_data):
    """Test ConfigEntryNotReady when API raises an exception during entry setup."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    # In this case we are testing the condition where async_setup_entry raises
    # ConfigEntryNotReady using the `error_on_get_data` fixture which simulates
    # an error.
    result = await hass.config_entries.async_setup(config_entry.entry_id)
    assert result is False
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_entry_update_failed(hass):
    """Ensure UpdateFailed from refresh propagates to ConfigEntryNotReady."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="fail")
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.nexblue_hass.NexBlueDataUpdateCoordinator.async_refresh",
        AsyncMock(side_effect=UpdateFailed("boom")),
    ):
        result = await hass.config_entries.async_setup(config_entry.entry_id)

    assert result is False
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_async_unload_entry_without_platforms(hass, bypass_get_data):
    """async_unload_entry should handle coordinators without platforms."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        options={platform: False for platform in PLATFORMS},
        entry_id="unload-empty",
    )
    config_entry.add_to_hass(hass)

    bypass_get_data.return_value = {"chargers": []}

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    coordinator.platforms = []
    hass.data[DOMAIN].pop("_services_registered", None)

    assert await async_unload_entry(hass, config_entry) is True
    assert DOMAIN not in hass.data


async def test_async_reload_entry_delegates(hass):
    """async_reload_entry should call the Home Assistant reload helper."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="reload")
    config_entry.add_to_hass(hass)

    with patch.object(
        hass.config_entries,
        "async_reload",
        AsyncMock(return_value=None),
    ) as mock_reload:
        await async_reload_entry(hass, config_entry)
        mock_reload.assert_awaited_once_with(config_entry.entry_id)


async def test_coordinator_uses_cached_session_when_refresh_skipped(hass):
    """_async_update_data should backfill cached sessions when skipping refresh."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="cache")
    client = AsyncMock()
    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=client,
        enable_diagnostics=True,
    )

    coordinator._sessions_cache = {"NB1": {"duration": 42}}  # noqa: SLF001
    coordinator._next_sessions_refresh = dt_util.utcnow() + timedelta(minutes=5)  # noqa: SLF001

    client.async_get_data.return_value = {"chargers": [{"serial_number": "NB1"}]}

    result = await coordinator._async_update_data()
    assert result["chargers"][0]["last_session"]["duration"] == 42
