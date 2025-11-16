"""Global fixtures for NexBlue integration."""

from unittest.mock import AsyncMock, patch

import pytest

try:  # Sockets are blocked by default via pytest_socket in the HA test plugin.
    import pytest_socket
except ImportError:  # pragma: no cover - pytest-socket is part of dev deps
    pytest_socket = None
else:
    _orig_allow_hosts = pytest_socket.socket_allow_hosts

    def _allow_local_hosts(_hosts=None, *, allow_unix_socket=False):
        return _orig_allow_hosts(
            ["127.0.0.1", "localhost", "::1"],
            allow_unix_socket=allow_unix_socket,
        )

    pytest_socket.socket_allow_hosts = _allow_local_hosts
    pytest_socket.disable_socket = lambda *_, **__: None

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.hookimpl(trylast=True)
def pytest_runtest_setup(item):
    """Re-enable the event loop socket support that Home Assistant needs."""
    _ = item  # keep signature for pluggy while appeasing linters
    if pytest_socket is None:
        return

    pytest_socket.enable_socket()
    pytest_socket.socket_allow_hosts(["127.0.0.1", "localhost", "::1"])  # no inet calls


@pytest.fixture(autouse=True)
def allow_localhost_sockets():
    """Ensure localhost sockets stay available once tests start running."""
    if pytest_socket is None:
        yield
        return

    pytest_socket.enable_socket()
    pytest_socket.socket_allow_hosts(["127.0.0.1", "localhost", "::1"])
    yield
    pytest_socket.enable_socket()
    pytest_socket.socket_allow_hosts(["127.0.0.1", "localhost", "::1"])


# This fixture is used to prevent HomeAssistant from attempting to create and dismiss persistent
# notifications. These calls would fail without this fixture since the persistent_notification
# integration is never loaded during a test.
@pytest.fixture(name="skip_notifications", autouse=True)
def skip_notifications_fixture():
    """Skip notification calls."""
    with patch("homeassistant.components.persistent_notification.async_create"), patch(
        "homeassistant.components.persistent_notification.async_dismiss"
    ):
        yield


# This fixture, when used, will result in calls to async_get_data to return None. To have the call
# return a value, we would add the `return_value=<VALUE_TO_RETURN>` parameter to the patch call.
@pytest.fixture(name="bypass_get_data")
def bypass_get_data_fixture():
    """Skip calls to get data from API."""
    with patch(
        "custom_components.nexblue_hass.NexBlueApiClient.async_get_data",
        AsyncMock(),
    ) as mock_get_data:
        yield mock_get_data


# In this fixture, we are forcing calls to async_get_data to raise an Exception. This is useful
# for exception handling.
@pytest.fixture(name="error_on_get_data")
def error_get_data_fixture():
    """Simulate error when retrieving data from API."""
    with patch(
        "custom_components.nexblue_hass.NexBlueApiClient.async_get_data",
        new_callable=AsyncMock,
        side_effect=Exception,
    ):
        yield


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading this custom integration in Home Assistant tests."""
    yield
