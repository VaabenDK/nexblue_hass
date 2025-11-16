"""Tests for NexBlue API client."""

import asyncio
import socket
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.nexblue_hass.api import NexBlueApiClient

API_BASE = "https://api.nexblue.com/third_party/openapi"

pytestmark = pytest.mark.asyncio


async def test_api_client_core(hass, aioclient_mock, caplog):
    """Exercise API helper methods with mocked responses."""

    api = NexBlueApiClient("test@example.com", "password", async_get_clientsession(hass))

    # Authentication
    aioclient_mock.post(
        f"{API_BASE}/account/login",
        json={"access_token": "token", "refresh_token": "refresh", "expires_in": 3600},
    )

    charger_serial = "NB123456"

    # Charger discovery and status
    aioclient_mock.get(
        f"{API_BASE}/chargers",
        json={"data": [{"serial_number": charger_serial}]},
    )
    aioclient_mock.get(
        f"{API_BASE}/chargers/{charger_serial}",
        json={"serial_number": charger_serial, "model": "Edge"},
    )
    aioclient_mock.get(
        f"{API_BASE}/chargers/{charger_serial}/cmd/status",
        json={
            "charging_state": 0,
            "power": 0,
            "energy": 0.0,
            "lifetime_energy": 10.5,
            "current_limit": 16,
            "network_status": 1,
            "voltage_list": [230, 231, 229],
            "current_list": [0, 0, 0],
            "circuit_fuse": 20,
            "cable_current": 16,
            "plug_and_charging": 0,
            "force_single": 1,
            "brightness": 80,
            "uk_reg": True,
        },
    )
    aioclient_mock.get(
        f"{API_BASE}/chargers/{charger_serial}/cmd/schedule",
        json={
            "schedule_mode": 2,
            "charge_schedules": [],
            "offpeak_schedules": [],
            "eco_schedules": [],
        },
    )

    # Session history for extended data
    aioclient_mock.get(
        f"{API_BASE}/sessions/charger/{charger_serial}",
        json={
            "data": [
                {
                    "start_timestamp": 1,
                    "end_timestamp": 61,
                    "consumption": 1.5,
                    "start_reason": "Remote",
                    "stop_reason": "Complete",
                    "operator_type": 0,
                }
            ]
        },
    )

    data = await api.async_get_data(include_schedule=True, include_sessions=True)
    assert data["chargers"][0]["serial_number"] == charger_serial
    assert data["chargers"][0]["status"]["current_limit"] == 16
    assert data["chargers"][0]["last_session"]["consumption"] == 1.5

    # Command helpers
    aioclient_mock.post(
        f"{API_BASE}/chargers/{charger_serial}/cmd/set_current_limit",
        json={"result": 0},
    )
    assert await api.async_set_current_limit(charger_serial, 20)

    aioclient_mock.put(
        f"{API_BASE}/chargers/{charger_serial}/cmd/schedule",
        json={"result": 0},
    )
    assert await api.async_update_schedule_item(
        charger_serial,
        schedule_mode=2,
        schedule_item={
            "start_hour": 1,
            "start_minute": 0,
            "stop_hour": 2,
            "stop_minute": 0,
            "repeat_days": [1, 2],
            "enabled": True,
        },
        schedule_index=0,
    )

    aioclient_mock.delete(
        f"{API_BASE}/chargers/{charger_serial}/cmd/schedule",
        json={"result": 0},
    )
    assert await api.async_delete_schedule_item(charger_serial, schedule_mode=2, schedule_index=0)

    aioclient_mock.put(
        f"{API_BASE}/chargers/{charger_serial}/cmd/schedule/config",
        json={"result": 0},
    )
    assert await api.async_set_schedule_mode(charger_serial, schedule_mode=2)

    # Error handling paths in api_wrapper
    caplog.clear()
    aioclient_mock.put(
        "https://example.com/timeout",
        exc=asyncio.TimeoutError,
    )
    assert (
        await api.api_wrapper("put", "https://example.com/timeout")
        is None
    )
    assert any("Timeout error fetching information" in msg for *_, msg in caplog.record_tuples)

    caplog.clear()
    aioclient_mock.post(
        "https://example.com/client-error",
        exc=aiohttp.ClientError,
    )
    assert (
        await api.api_wrapper("post", "https://example.com/client-error")
        is None
    )
    assert any("Error fetching information" in msg for *_, msg in caplog.record_tuples)

    caplog.clear()
    aioclient_mock.post("https://example.com/exception", exc=Exception)
    assert (
        await api.api_wrapper("post", "https://example.com/exception")
        is None
    )
    assert any("Something really wrong happened" in msg for *_, msg in caplog.record_tuples)

    caplog.clear()
    aioclient_mock.post("https://example.com/type-error", exc=TypeError)
    assert (
        await api.api_wrapper("post", "https://example.com/type-error")
        is None
    )
    assert any("Error parsing information" in msg for *_, msg in caplog.record_tuples)


async def test_api_login_failure(hass, aioclient_mock):
    """Ensure login returns False when credentials are rejected."""
    api = NexBlueApiClient("user@example.com", "bad", async_get_clientsession(hass))

    aioclient_mock.post(f"{API_BASE}/account/login", json={"error": "invalid"})
    assert await api.async_login() is False


async def test_api_refresh_token_behaviour(hass, aioclient_mock):
    """Exercise refresh token success path and header updates."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))
    api._refresh_token = "stale"  # noqa: SLF001 - direct setup for test

    aioclient_mock.post(
        f"{API_BASE}/account/refresh_token",
        json={"access_token": "fresh", "refresh_token": "renewed", "expires_in": 120},
    )

    assert await api.async_refresh_token() is True
    assert api._headers["Authorization"] == "Bearer fresh"  # noqa: SLF001
    assert api._refresh_token == "renewed"  # noqa: SLF001


async def test_api_refresh_token_fallback_to_login(hass, aioclient_mock):
    """Refresh should fall back to login when refresh_token endpoint fails."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))
    api._refresh_token = "stale"  # noqa: SLF001

    aioclient_mock.post(f"{API_BASE}/account/refresh_token", json={"error": "bad"})
    with patch.object(api, "async_login", AsyncMock(return_value=True)) as mock_login:
        assert await api.async_refresh_token() is True
        mock_login.assert_awaited_once()


async def test_api_refresh_token_without_existing_token(hass):
    """Refreshing without a stored token should re-login."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_login", AsyncMock(return_value=True)) as mock_login:
        assert await api.async_refresh_token() is True
        mock_login.assert_awaited_once()


async def test_api_ensure_token_valid_branches(hass):
    """Cover async_ensure_token_valid for login, refresh, and valid scenarios."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_login", AsyncMock(return_value=True)) as mock_login:
        assert await api.async_ensure_token_valid() is True
        mock_login.assert_awaited_once()

    api._access_token = "token"  # noqa: SLF001
    api._token_expires_at = datetime.now() - timedelta(seconds=1)  # noqa: SLF001
    with patch.object(api, "async_refresh_token", AsyncMock(return_value=True)) as mock_refresh:
        assert await api.async_ensure_token_valid() is True
        mock_refresh.assert_awaited_once()

    api._token_expires_at = datetime.now() + timedelta(seconds=120)  # noqa: SLF001
    assert await api.async_ensure_token_valid() is True


async def test_api_start_stop_commands(hass):
    """Validate start/stop charging success and failure paths."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(
            side_effect=[
                {"result": 1},
                {"result": 0},
                {"result": 0},
                {"result": 5},
            ]
        )

        assert await api.async_start_charging("NB1") is True
        assert await api.async_start_charging("NB1") is False
        assert await api.async_stop_charging("NB1") is True
        assert await api.async_stop_charging("NB1") is False

        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_stop_charging("NB1") is False


async def test_api_start_charging_exception(hass):
    """Start charging should handle unexpected exceptions."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_start_charging("NB1") is False


async def test_api_command_failures(hass):
    """Cover false returns for command helpers when API reports failure."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(return_value={"result": 1})
        assert await api.async_set_current_limit("NB1", 10) is False

        api.api_wrapper.return_value = {"result": 1}
        assert await api.async_update_schedule_item("NB1", 2, {}, 0) is False

        api.api_wrapper.return_value = {"result": 1}
        assert await api.async_delete_schedule_item("NB1", 2, 0) is False

        api.api_wrapper.return_value = {"result": 1}
        assert await api.async_set_schedule_mode("NB1", 2) is False


async def test_api_command_exception_paths(hass):
    """Command helpers should swallow unexpected exceptions."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_set_current_limit("NB1", 15) is False

        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_update_schedule_item("NB1", 2, {}, 0) is False

        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_delete_schedule_item("NB1", 2, 0) is False

        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_set_schedule_mode("NB1", 2) is False


async def test_api_get_data_error_cases(hass):
    """Verify async_get_data gracefully handles auth failure and bad payloads."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_get_data() == {}

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(return_value={})
        assert await api.async_get_data() == {}

        api.api_wrapper = AsyncMock(return_value={"unexpected": []})
        assert await api.async_get_data() == {}

        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_get_data() == {}


async def test_api_get_sessions_failure(hass):
    """Ensure async_get_sessions handles auth failure and API errors."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_get_sessions("NB1") is None

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=True)):
        api.api_wrapper = AsyncMock(side_effect=Exception("boom"))
        assert await api.async_get_sessions("NB1") is None


async def test_api_command_auth_guards(hass):
    """Every command should short-circuit when authentication fails."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_start_charging("NB1") is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_stop_charging("NB1") is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_set_current_limit("NB1", 16) is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_update_schedule_item("NB1", 2, {}, 0) is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_delete_schedule_item("NB1", 2, 0) is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_set_schedule_mode("NB1", 2) is False

    with patch.object(api, "async_ensure_token_valid", AsyncMock(return_value=False)):
        assert await api.async_get_sessions("NB1") is None


async def test_api_helper_functions():
    """Cover helper utilities for sessions and datetime formatting."""
    assert (
        NexBlueApiClient._extract_last_session({"data": []})  # type: ignore[arg-type]
        is None
    )

    session_payload = {
        "data": [
            {"end_timestamp": 100, "start_timestamp": 1, "consumption": 0.5, "stop_reason": "Done"},
            {"end_timestamp": 200, "start_timestamp": 10, "consumption": 0.7},
        ]
    }
    last_session = NexBlueApiClient._extract_last_session(session_payload)  # type: ignore[arg-type]
    assert last_session["end_timestamp"] == 200
    assert last_session["duration"] == 190

    dt = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert NexBlueApiClient._format_datetime(dt).endswith("Z")

    naive = datetime(2024, 1, 1, 12, 30, 15)
    assert NexBlueApiClient._format_datetime(naive) == "2024-01-01T12:30:15"


async def test_api_wrapper_invalid_method(hass):
    """Unsupported HTTP methods should return None."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))
    assert await api.api_wrapper("trace", "https://example.com") is None


async def test_api_wrapper_patch_support(hass, aioclient_mock):
    """PATCH requests should be routed through the session."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    aioclient_mock.patch("https://example.com/resource", json={"ok": True})
    assert await api.api_wrapper("patch", "https://example.com/resource") == {"ok": True}


async def test_api_wrapper_keyerror_handling(hass):
    """json parsing errors should be caught gracefully."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    response = AsyncMock()
    response.status = 200
    response.json = AsyncMock(side_effect=KeyError("missing"))

    cm = AsyncMock()
    cm.__aenter__.return_value = response
    cm.__aexit__.return_value = AsyncMock(return_value=None)

    api._session.get = AsyncMock(return_value=cm)  # type: ignore[attr-defined]

    assert await api.api_wrapper("get", "https://example.com/keyerror") is None


async def test_api_wrapper_socket_error(hass, aioclient_mock):
    """DNS resolution errors should be handled."""
    api = NexBlueApiClient("user@example.com", "pass", async_get_clientsession(hass))

    aioclient_mock.get("https://example.com/dns", exc=socket.gaierror("dns"))

    assert await api.api_wrapper("get", "https://example.com/dns") is None
