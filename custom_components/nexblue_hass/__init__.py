"""
Custom integration to integrate NexBlue with Home Assistant.

For more details about this integration, please refer to
https://github.com/AndrewBarber/nexblue_hass
"""

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.core_config import Config
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .api import NexBlueApiClient
from .const import (
    CONF_ENABLE_DIAGNOSTICS,
    CONF_PASSWORD,
    CONF_USERNAME,
    DOMAIN,
    PLATFORMS,
    SERVICE_DELETE_SCHEDULE,
    SERVICE_REFRESH_SESSIONS,
    SERVICE_SET_CURRENT_LIMIT,
    SERVICE_SET_SCHEDULE_MODE,
    SERVICE_UPDATE_SCHEDULE,
    STARTUP_MESSAGE,
)

SCAN_INTERVAL = timedelta(seconds=30)
SESSION_REFRESH_INTERVAL = timedelta(minutes=30)
_SERVICES_REGISTERED = "_services_registered"

SCHEDULE_MODE_LABEL_TO_VALUE = {"off_peak": 0, "schedule_charge": 2}

_LOGGER: logging.Logger = logging.getLogger(__package__)

# This integration only uses config entry
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: Config):
    """Set up this integration using YAML is not supported."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up this integration using UI."""
    if hass.data.get(DOMAIN) is None:
        hass.data.setdefault(DOMAIN, {})
        _LOGGER.info(STARTUP_MESSAGE)

    username = entry.data.get(CONF_USERNAME)
    password = entry.data.get(CONF_PASSWORD)
    enable_diagnostics = entry.options.get(
        CONF_ENABLE_DIAGNOSTICS, entry.data.get(CONF_ENABLE_DIAGNOSTICS, True)
    )

    session = async_get_clientsession(hass)
    client = NexBlueApiClient(username, password, session)

    coordinator = NexBlueDataUpdateCoordinator(
        hass,
        entry=entry,
        client=client,
        enable_diagnostics=enable_diagnostics,
    )
    try:
        await coordinator.async_refresh()
    except UpdateFailed as err:
        raise ConfigEntryNotReady from err

    if not coordinator.last_update_success:
        raise ConfigEntryNotReady

    hass.data[DOMAIN][entry.entry_id] = coordinator
    entry.runtime_data = coordinator

    await _async_register_services(hass)

    # Set up all platforms for this device
    platforms_to_setup = [
        platform for platform in PLATFORMS if entry.options.get(platform, True)
    ]
    if platforms_to_setup:
        coordinator.platforms.extend(platforms_to_setup)
        await hass.config_entries.async_forward_entry_setups(entry, platforms_to_setup)

    entry.add_update_listener(async_reload_entry)
    return True


class NexBlueDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching data from the API."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        entry: ConfigEntry,
        client: NexBlueApiClient,
        enable_diagnostics: bool,
    ) -> None:
        """Initialize."""
        self.api = client
        self.platforms = []
        self.enable_diagnostics = enable_diagnostics
        self._sessions_cache: dict[str, dict] = {}
        self._next_sessions_refresh = dt_util.utcnow() - SESSION_REFRESH_INTERVAL

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            config_entry=entry,
        )

    async def _async_update_data(self):
        """Update data via library."""
        try:
            include_sessions = dt_util.utcnow() >= self._next_sessions_refresh
            data = await self.api.async_get_data(
                include_schedule=True,
                include_sessions=include_sessions,
            )

            chargers = data.get("chargers", []) if isinstance(data, dict) else []

            if include_sessions:
                now = dt_util.utcnow()
                for charger in chargers:
                    serial_number = charger.get("serial_number")
                    if serial_number:
                        self._sessions_cache[serial_number] = charger.get(
                            "last_session", {}
                        )
                self._next_sessions_refresh = now + SESSION_REFRESH_INTERVAL
            else:
                for charger in chargers:
                    serial_number = charger.get("serial_number")
                    if serial_number and serial_number in self._sessions_cache:
                        charger.setdefault(
                            "last_session", self._sessions_cache[serial_number]
                        )

            return data
        except Exception as exception:
            raise UpdateFailed() from exception

    def schedule_sessions_refresh(self) -> None:
        """Force sessions to refresh on next update."""
        self._next_sessions_refresh = dt_util.utcnow() - timedelta(seconds=1)


async def _async_register_services(hass: HomeAssistant) -> None:
    """Register integration services once."""

    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(_SERVICES_REGISTERED):
        return

    async def _async_resolve_coordinators(serial_number: str | None):
        matched = []
        for value in hass.data.get(DOMAIN, {}).values():
            if isinstance(value, NexBlueDataUpdateCoordinator):
                if serial_number is None:
                    matched.append(value)
                else:
                    chargers = value.data.get("chargers", []) if value.data else []
                    if any(
                        charger.get("serial_number") == serial_number
                        for charger in chargers
                    ):
                        matched.append(value)
        return matched

    async def _async_get_single_coordinator(serial_number: str) -> NexBlueDataUpdateCoordinator:
        coordinators = await _async_resolve_coordinators(serial_number)
        if not coordinators:
            raise HomeAssistantError(
                f"No NexBlue charger with serial '{serial_number}' is available"
            )
        if len(coordinators) > 1:
            _LOGGER.debug(
                "Multiple coordinators matched serial %s; using the first match",
                serial_number,
            )
        return coordinators[0]

    async def _handle_set_current_limit(call):
        serial = call.data["serial_number"]
        current_limit = call.data["current_limit"]
        coordinator = await _async_get_single_coordinator(serial)
        success = await coordinator.api.async_set_current_limit(serial, current_limit)
        if not success:
            raise HomeAssistantError("Failed to set current limit")
        await coordinator.async_request_refresh()

    async def _handle_update_schedule(call):
        serial = call.data["serial_number"]
        schedule_mode_label = call.data["schedule_mode"]
        schedule_mode = SCHEDULE_MODE_LABEL_TO_VALUE[schedule_mode_label]
        coordinator = await _async_get_single_coordinator(serial)

        schedule_item = {
            "start_hour": call.data["start_hour"],
            "start_minute": call.data["start_minute"],
            "stop_hour": call.data["stop_hour"],
            "stop_minute": call.data["stop_minute"],
            "repeat_days": call.data.get("repeat_days") or [],
            "enabled": call.data["enabled"],
        }

        success = await coordinator.api.async_update_schedule_item(
            serial,
            schedule_mode,
            schedule_item,
            call.data["schedule_index"],
        )
        if not success:
            raise HomeAssistantError("Failed to update schedule")
        await coordinator.async_request_refresh()

    async def _handle_delete_schedule(call):
        serial = call.data["serial_number"]
        schedule_mode_label = call.data["schedule_mode"]
        schedule_mode = SCHEDULE_MODE_LABEL_TO_VALUE[schedule_mode_label]
        coordinator = await _async_get_single_coordinator(serial)

        success = await coordinator.api.async_delete_schedule_item(
            serial,
            schedule_mode,
            call.data["schedule_index"],
        )
        if not success:
            raise HomeAssistantError("Failed to delete schedule")
        await coordinator.async_request_refresh()

    async def _handle_set_schedule_mode(call):
        serial = call.data["serial_number"]
        schedule_mode_label = call.data["schedule_mode"]
        schedule_mode = SCHEDULE_MODE_LABEL_TO_VALUE[schedule_mode_label]
        coordinator = await _async_get_single_coordinator(serial)

        success = await coordinator.api.async_set_schedule_mode(serial, schedule_mode)
        if not success:
            raise HomeAssistantError("Failed to set schedule mode")
        await coordinator.async_request_refresh()

    async def _handle_refresh_sessions(call):
        serial = call.data.get("serial_number")
        coordinators = await _async_resolve_coordinators(serial)
        if not coordinators:
            if serial:
                raise HomeAssistantError(
                    f"No NexBlue charger with serial '{serial}' is available"
                )
            raise HomeAssistantError("No NexBlue chargers are configured")

        for coordinator in coordinators:
            coordinator.schedule_sessions_refresh()
            await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CURRENT_LIMIT,
        _handle_set_current_limit,
        schema=vol.Schema(
            {
                vol.Required("serial_number"): str,
                vol.Required("current_limit"): vol.All(int, vol.Range(min=6, max=32)),
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_UPDATE_SCHEDULE,
        _handle_update_schedule,
        schema=vol.Schema(
            {
                vol.Required("serial_number"): str,
                vol.Required("schedule_mode"): vol.In(
                    list(SCHEDULE_MODE_LABEL_TO_VALUE)
                ),
                vol.Required("schedule_index"): vol.All(int, vol.Range(min=0)),
                vol.Required("start_hour"): vol.All(int, vol.Range(min=0, max=23)),
                vol.Required("start_minute"): vol.All(int, vol.Range(min=0, max=59)),
                vol.Required("stop_hour"): vol.All(int, vol.Range(min=0, max=23)),
                vol.Required("stop_minute"): vol.All(int, vol.Range(min=0, max=59)),
                vol.Optional("repeat_days", default=list): [
                    vol.All(int, vol.Range(min=1, max=7))
                ],
                vol.Required("enabled"): bool,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_SCHEDULE,
        _handle_delete_schedule,
        schema=vol.Schema(
            {
                vol.Required("serial_number"): str,
                vol.Required("schedule_mode"): vol.In(
                    list(SCHEDULE_MODE_LABEL_TO_VALUE)
                ),
                vol.Required("schedule_index"): vol.All(int, vol.Range(min=0)),
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SCHEDULE_MODE,
        _handle_set_schedule_mode,
        schema=vol.Schema(
            {
                vol.Required("serial_number"): str,
                vol.Required("schedule_mode"): vol.In(
                    list(SCHEDULE_MODE_LABEL_TO_VALUE)
                ),
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_SESSIONS,
        _handle_refresh_sessions,
        schema=vol.Schema({vol.Optional("serial_number"): str}),
    )

    domain_data[_SERVICES_REGISTERED] = True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Handle removal of an entry."""
    domain_data = hass.data.get(DOMAIN)
    if not domain_data or entry.entry_id not in domain_data:
        return True

    coordinator = domain_data[entry.entry_id]
    platforms_to_unload = [
        platform for platform in PLATFORMS if platform in coordinator.platforms
    ]
    if platforms_to_unload:
        unloaded = await hass.config_entries.async_unload_platforms(
            entry, platforms_to_unload
        )
    else:
        unloaded = True

    if unloaded:
        domain_data.pop(entry.entry_id)
        entry.runtime_data = None
        coordinator.platforms = []
        if not domain_data:
            hass.data.pop(DOMAIN)

    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)
