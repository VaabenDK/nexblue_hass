"""Tests for base NexBlue entity."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nexblue_hass import NexBlueDataUpdateCoordinator
from custom_components.nexblue_hass.const import DOMAIN
from custom_components.nexblue_hass.entity import NexBlueEntity

from .const import MOCK_CONFIG

pytestmark = pytest.mark.asyncio


class _DummyEntity(NexBlueEntity):
    """Simple concrete entity for testing."""

    @property
    def name(self) -> str:
        return "dummy"


async def test_extra_state_attributes(hass):
    """Ensure shared extra attributes are provided."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="entity")
    config_entry.add_to_hass(hass)

    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=AsyncMock(),
        enable_diagnostics=True,
    )

    entity = _DummyEntity(coordinator=coordinator, config_entry=config_entry)
    assert entity.extra_state_attributes == {
        "attribution": "Data provided by NexBlue API",
        "integration": DOMAIN,
    }

