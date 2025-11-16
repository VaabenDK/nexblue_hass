"""Constants for NexBlue EV Charger integration."""

# Base component constants
NAME = "NexBlue EV Charger"
DOMAIN = "nexblue_hass"
DOMAIN_DATA = f"{DOMAIN}_data"
VERSION = "0.1.0"

ATTRIBUTION = "Data provided by NexBlue API"
ISSUE_URL = "https://github.com/AndrewBarber/nexblue_hass/issues"

# Icons
ICON = "mdi:format-quote-close"

# Device classes
BINARY_SENSOR_DEVICE_CLASS = "connectivity"

# Platforms
BINARY_SENSOR = "binary_sensor"
SENSOR = "sensor"
SWITCH = "switch"
NUMBER = "number"
PLATFORMS = [BINARY_SENSOR, SENSOR, SWITCH, NUMBER]


# Configuration and options
CONF_ENABLED = "enabled"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_ENABLE_DIAGNOSTICS = "enable_diagnostics"

# Services
SERVICE_SET_CURRENT_LIMIT = "set_current_limit"
SERVICE_UPDATE_SCHEDULE = "update_schedule"
SERVICE_DELETE_SCHEDULE = "delete_schedule"
SERVICE_SET_SCHEDULE_MODE = "set_schedule_mode"
SERVICE_REFRESH_SESSIONS = "refresh_sessions"

# Defaults
DEFAULT_NAME = DOMAIN


STARTUP_MESSAGE = f"""
-------------------------------------------------------------------
{NAME}
Version: {VERSION}
This is a custom integration!
If you have any issues with this you need to open an issue here:
{ISSUE_URL}
-------------------------------------------------------------------
"""
