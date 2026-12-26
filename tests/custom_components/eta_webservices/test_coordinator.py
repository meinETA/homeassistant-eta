"""Unit tests for coordinator update interval configuration."""

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from xml.parsers.expat import ExpatError

from aiohttp import ClientError, ClientSession
import pytest

from custom_components.eta_webservices.api import ValueBatch, ValueRequest
from custom_components.eta_webservices.const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    COORDINATOR_WARNING_INTERVAL,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
    DEFAULT_UPDATE_INTERVAL,
    FLOAT_DICT,
    LAST_COORDINATOR_WARNING_TIMESTAMP,
    PAUSE_COORDINATORS_MAX_DURATION,
    PAUSE_COORDINATORS_START_TIMESTAMP,
    PENDING_DICT,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.coordinator import (
    ETAErrorUpdateCoordinator,
    ETAFastUpdateCoordinator,
    ETAPendingNodeCoordinator,
    ETASensorUpdateCoordinator,
    ETAWritableUpdateCoordinator,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.update_coordinator import UpdateFailed

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_hass():
    """Lightweight MagicMock standing in for HomeAssistant."""
    return MagicMock()


@pytest.fixture
def mock_client_session():
    """Patch async_get_clientsession so coordinators never create a real session."""
    with patch(
        "custom_components.eta_webservices.coordinator.async_get_clientsession",
        return_value=MagicMock(spec=ClientSession),
    ):
        yield


@pytest.fixture(autouse=True)
def mock_frame_report():
    """Suppress HA's frame-helper deprecation check (requires real hass setup)."""
    with patch("homeassistant.helpers.frame.report_usage"):
        yield


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _client():
    """Return a mocked ETA client which reads no values."""
    client = MagicMock()
    client.read_values = AsyncMock(return_value=ValueBatch())
    return client


def _interval_config(update_interval=DEFAULT_UPDATE_INTERVAL):
    """Return a minimal config dict for coordinator instantiation."""
    return {
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 8080,
        UPDATE_INTERVAL: update_interval,
        PENDING_DICT: {},
        CHOSEN_FLOAT_SENSORS: [],
        CHOSEN_SWITCHES: [],
        CHOSEN_TEXT_SENSORS: [],
        CHOSEN_WRITABLE_SENSORS: [],
        CHOSEN_PENDING_SENSORS: [],
        FLOAT_DICT: {},
        SWITCHES_DICT: {},
        TEXT_DICT: {},
        WRITABLE_DICT: {},
    }


# ---------------------------------------------------------------------------
# Update interval tests
# ---------------------------------------------------------------------------


def test_sensor_coordinator_uses_configured_interval(mock_hass, mock_client_session):
    """ETASensorUpdateCoordinator uses the exact user-configured interval."""
    coordinator = ETASensorUpdateCoordinator(mock_hass, _interval_config(30))
    assert coordinator.update_interval == timedelta(seconds=30)


def test_writable_coordinator_uses_configured_interval(mock_hass, mock_client_session):
    """ETAWritableUpdateCoordinator uses the exact user-configured interval."""
    coordinator = ETAWritableUpdateCoordinator(mock_hass, _interval_config(30))
    assert coordinator.update_interval == timedelta(seconds=30)


def test_error_coordinator_uses_double_interval(mock_hass, mock_client_session):
    """ETAErrorUpdateCoordinator uses 2× the user-configured interval."""
    coordinator = ETAErrorUpdateCoordinator(mock_hass, _interval_config(30))
    assert coordinator.update_interval == timedelta(seconds=60)


def test_pending_coordinator_uses_five_times_interval(mock_hass, mock_client_session):
    """ETAPendingNodeCoordinator uses 5× the user-configured interval."""
    entry = MagicMock(spec=ConfigEntry)
    entry.pref_disable_polling = False
    coordinator = ETAPendingNodeCoordinator(mock_hass, _interval_config(30), entry)
    assert coordinator.update_interval == timedelta(seconds=150)


def test_coordinators_default_to_60s_when_interval_not_set(
    mock_hass, mock_client_session
):
    """Entries that pre-date this feature (no UPDATE_INTERVAL key) fall back to 60 s."""
    config = _interval_config()
    config.pop(UPDATE_INTERVAL)
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)
    assert coordinator.update_interval == timedelta(seconds=DEFAULT_UPDATE_INTERVAL)


def test_all_coordinators_respect_120s_interval(mock_hass, mock_client_session):
    """Verify multiplier chain at the upper bound (120 s)."""
    entry = MagicMock(spec=ConfigEntry)
    entry.pref_disable_polling = False
    config = _interval_config(120)

    assert ETASensorUpdateCoordinator(mock_hass, config).update_interval == timedelta(
        seconds=120
    )
    assert ETAWritableUpdateCoordinator(mock_hass, config).update_interval == timedelta(
        seconds=120
    )
    assert ETAErrorUpdateCoordinator(mock_hass, config).update_interval == timedelta(
        seconds=240
    )
    assert ETAPendingNodeCoordinator(
        mock_hass, config, entry
    ).update_interval == timedelta(seconds=600)


# ---------------------------------------------------------------------------
# Warning behaviour tests
# ---------------------------------------------------------------------------

_TIME_MODULE = "custom_components.eta_webservices.coordinator.time"
_LOGGER_MODULE = "custom_components.eta_webservices.coordinator._LOGGER"
_INTERVAL = 60  # update_interval used in all warning tests


# -- ETASensorUpdateCoordinator ---------------------------------------------


async def test_sensor_coordinator_warns_when_update_exceeds_interval(
    mock_hass, mock_client_session
):
    """A warning is logged when elapsed > update_interval and no recent warning exists."""
    config = _interval_config(_INTERVAL)
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL + 10.0]
        mock_time.time.return_value = COORDINATOR_WARNING_INTERVAL + 1.0

        await coordinator._async_update_data()

    mock_logger.warning.assert_called_once()
    assert (
        config[LAST_COORDINATOR_WARNING_TIMESTAMP] == COORDINATOR_WARNING_INTERVAL + 1.0
    )


async def test_sensor_coordinator_no_warn_when_update_within_interval(
    mock_hass, mock_client_session
):
    """No warning is logged when elapsed <= update_interval."""
    config = _interval_config(_INTERVAL)
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL - 10.0]
        mock_time.time.return_value = COORDINATOR_WARNING_INTERVAL + 1.0

        await coordinator._async_update_data()

    mock_logger.warning.assert_not_called()


async def test_sensor_coordinator_no_second_warn_within_warning_interval(
    mock_hass, mock_client_session
):
    """A second warning is suppressed when less than COORDINATOR_WARNING_INTERVAL has passed."""
    config = _interval_config(_INTERVAL)
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)
    # Simulate a recent warning 1 second ago.
    recent_ts = 5000.0
    config[LAST_COORDINATOR_WARNING_TIMESTAMP] = recent_ts

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL + 10.0]
        mock_time.time.return_value = recent_ts + 1.0  # only 1 s since last warning

        await coordinator._async_update_data()

    mock_logger.warning.assert_not_called()


async def test_sensor_coordinator_warns_again_after_warning_interval(
    mock_hass, mock_client_session
):
    """A warning fires again once COORDINATOR_WARNING_INTERVAL seconds have elapsed."""
    config = _interval_config(_INTERVAL)
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        # First call: fires warning, timestamp recorded as 1000.0.
        # Second call: COORDINATOR_WARNING_INTERVAL + 1 s have passed → fires again.
        mock_time.monotonic.side_effect = [
            0.0,
            _INTERVAL + 10.0,  # first call
            0.0,
            _INTERVAL + 10.0,  # second call
        ]
        # time.time() must exceed COORDINATOR_WARNING_INTERVAL on the first call
        # (since LAST_COORDINATOR_WARNING_TIMESTAMP defaults to 0).
        first_ts = float(COORDINATOR_WARNING_INTERVAL + 1)
        second_ts = first_ts + COORDINATOR_WARNING_INTERVAL + 1.0
        mock_time.time.side_effect = [
            first_ts,
            first_ts,  # first call: check + record
            second_ts,
            second_ts,  # second call: check + record
        ]

        await coordinator._async_update_data()
        await coordinator._async_update_data()

    assert mock_logger.warning.call_count == 2


# -- ETAWritableUpdateCoordinator -------------------------------------------


@pytest.mark.parametrize("text_selected", [False, True])
async def test_writable_timeslots_are_polled_by_sensor_coordinator(
    mock_hass, mock_client_session, fake_read_values, text_selected
):
    """Regular and fast polling read each selected timeslot as a string once."""
    timeslot_uri = "/120/1/0/0/1"
    heated_timeslot_uri = "/120/1/0/0/2"
    number_uri = "/120/1/0/0/3"
    time_uri = "/120/1/0/0/4"
    text_endpoints = {
        "timeslot": {"url": timeslot_uri, "unit": CUSTOM_UNIT_TIMESLOT},
        "heated_timeslot": {
            "url": heated_timeslot_uri,
            "unit": CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
        },
    }
    writable_endpoints = {
        **{f"{name}_writable": endpoint for name, endpoint in text_endpoints.items()},
        "number_writable": {"url": number_uri, "unit": "°C"},
        "time_writable": {"url": time_uri, "unit": CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT},
    }
    config = {
        **_interval_config(),
        TEXT_DICT: text_endpoints,
        CHOSEN_TEXT_SENSORS: list(text_endpoints) if text_selected else [],
        WRITABLE_DICT: writable_endpoints,
        CHOSEN_WRITABLE_SENSORS: list(writable_endpoints),
    }
    sensor = ETASensorUpdateCoordinator(mock_hass, config)
    writable = ETAWritableUpdateCoordinator(mock_hass, config)
    entry = MagicMock(spec=ConfigEntry)
    entry.pref_disable_polling = True
    fast = ETAFastUpdateCoordinator(mock_hass, config, entry, sensor, writable)

    sensor_values = {
        timeslot_uri: "06:00 - 08:00",
        heated_timeslot_uri: "06:00 - 08:00 21",
    }
    writable_values = {number_uri: 23.0, time_uri: "07:00"}
    values = {**sensor_values, **writable_values}
    client = MagicMock()
    client.read_values = fake_read_values(values)
    sensor_requests = {
        ("value", uri): ValueRequest(uri, force_string_handling=True)
        for uri in sensor_values
    }
    writable_requests = {
        ("writable", uri): ValueRequest(uri) for uri in writable_values
    }

    with (
        patch(
            "custom_components.eta_webservices.coordinator.EtaAPI", return_value=client
        ),
        patch(
            "custom_components.eta_webservices.coordinator.async_fast_uris",
            return_value=(set(values), 0),
        ),
    ):
        await sensor.async_refresh()
        assert client.read_values.await_args.args[0] == sensor_requests
        assert sensor.data == sensor_values

        await writable.async_refresh()
        assert client.read_values.await_args.args[0] == writable_requests
        assert writable.data == writable_values

        sensor_values[timeslot_uri] = "07:00 - 09:00"
        sensor_values[heated_timeslot_uri] = "07:00 - 09:00 22"
        writable_values[number_uri] = 24.0
        writable_values[time_uri] = "08:00"
        values.update(sensor_values)
        values.update(writable_values)
        await fast.async_refresh()

    assert client.read_values.await_args.args[0] == sensor_requests | writable_requests
    assert fast.data == 4
    assert sensor.data == sensor_values
    assert writable.data == writable_values


def _make_writable_coordinator(mock_hass, update_interval=_INTERVAL):
    """Return an ETAWritableUpdateCoordinator with a mocked ETA client."""
    config = _interval_config(update_interval)
    coordinator = ETAWritableUpdateCoordinator(mock_hass, config)
    mock_client = MagicMock()
    mock_client.read_values = AsyncMock(return_value=ValueBatch())
    coordinator._create_eta_client = MagicMock(return_value=mock_client)
    return coordinator


async def test_writable_coordinator_warns_when_update_exceeds_interval(
    mock_hass, mock_client_session
):
    """A warning is logged when elapsed > update_interval and no recent warning exists."""
    coordinator = _make_writable_coordinator(mock_hass)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL + 10.0]
        mock_time.time.return_value = COORDINATOR_WARNING_INTERVAL + 1.0

        await coordinator._async_update_data()

    mock_logger.warning.assert_called_once()
    assert (
        coordinator.config[LAST_COORDINATOR_WARNING_TIMESTAMP]
        == COORDINATOR_WARNING_INTERVAL + 1.0
    )


async def test_writable_coordinator_no_warn_when_update_within_interval(
    mock_hass, mock_client_session
):
    """No warning is logged when elapsed <= update_interval."""
    coordinator = _make_writable_coordinator(mock_hass)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL - 10.0]
        mock_time.time.return_value = COORDINATOR_WARNING_INTERVAL + 1.0

        await coordinator._async_update_data()

    mock_logger.warning.assert_not_called()


async def test_writable_coordinator_no_second_warn_within_warning_interval(
    mock_hass, mock_client_session
):
    """A second warning is suppressed when less than COORDINATOR_WARNING_INTERVAL has passed."""
    coordinator = _make_writable_coordinator(mock_hass)
    recent_ts = 5000.0
    coordinator.config[LAST_COORDINATOR_WARNING_TIMESTAMP] = recent_ts

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [0.0, _INTERVAL + 10.0]
        mock_time.time.return_value = recent_ts + 1.0

        await coordinator._async_update_data()

    mock_logger.warning.assert_not_called()


async def test_writable_coordinator_warns_again_after_warning_interval(
    mock_hass, mock_client_session
):
    """A warning fires again once COORDINATOR_WARNING_INTERVAL seconds have elapsed."""
    coordinator = _make_writable_coordinator(mock_hass)

    with patch(_TIME_MODULE) as mock_time, patch(_LOGGER_MODULE) as mock_logger:
        mock_time.monotonic.side_effect = [
            0.0,
            _INTERVAL + 10.0,
            0.0,
            _INTERVAL + 10.0,
        ]
        first_ts = float(COORDINATOR_WARNING_INTERVAL + 1)
        second_ts = first_ts + COORDINATOR_WARNING_INTERVAL + 1.0
        mock_time.time.side_effect = [
            first_ts,
            first_ts,
            second_ts,
            second_ts,
        ]

        await coordinator._async_update_data()
        await coordinator._async_update_data()

    assert mock_logger.warning.call_count == 2


# ---------------------------------------------------------------------------
# Pause behaviour tests
# ---------------------------------------------------------------------------


# -- ETASensorUpdateCoordinator ---------------------------------------------


async def test_sensor_coordinator_skips_update_when_paused(
    mock_hass, mock_client_session
):
    """Returns {} immediately when PAUSE_COORDINATORS_START_TIMESTAMP is set and within window."""
    config = _interval_config()
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)
    coordinator._create_eta_client = MagicMock()

    start_ts = 1000.0
    config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + 10  # well within 600 s window
        result = await coordinator._async_update_data()

    assert result == {}
    coordinator._create_eta_client.assert_not_called()


async def test_sensor_coordinator_resumes_when_pause_expires(
    mock_hass, mock_client_session
):
    """Proceeds normally once PAUSE_COORDINATORS_MAX_DURATION has elapsed."""
    config = _interval_config()
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)
    coordinator._create_eta_client = MagicMock(return_value=_client())

    start_ts = 1000.0
    config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + PAUSE_COORDINATORS_MAX_DURATION + 1
        mock_time.monotonic.side_effect = [0.0, 1.0]  # elapsed < interval → no warning
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


async def test_sensor_coordinator_proceeds_when_no_pause_set(
    mock_hass, mock_client_session
):
    """Proceeds normally when PAUSE_COORDINATORS_START_TIMESTAMP is absent from config."""
    config = _interval_config()  # no pause key
    coordinator = ETASensorUpdateCoordinator(mock_hass, config)
    coordinator._create_eta_client = MagicMock(return_value=_client())

    with patch(_TIME_MODULE) as mock_time:
        mock_time.monotonic.side_effect = [0.0, 1.0]
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


# -- ETAWritableUpdateCoordinator -------------------------------------------


async def test_writable_coordinator_skips_update_when_paused(
    mock_hass, mock_client_session
):
    """Returns {} immediately when PAUSE_COORDINATORS_START_TIMESTAMP is set and within window."""
    coordinator = _make_writable_coordinator(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + 10
        result = await coordinator._async_update_data()

    assert result == {}
    coordinator._create_eta_client.assert_not_called()


async def test_writable_coordinator_resumes_when_pause_expires(
    mock_hass, mock_client_session
):
    """Proceeds normally once PAUSE_COORDINATORS_MAX_DURATION has elapsed."""
    coordinator = _make_writable_coordinator(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + PAUSE_COORDINATORS_MAX_DURATION + 1
        mock_time.monotonic.side_effect = [0.0, 1.0]
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


async def test_writable_coordinator_proceeds_when_no_pause_set(
    mock_hass, mock_client_session
):
    """Proceeds normally when PAUSE_COORDINATORS_START_TIMESTAMP is absent from config."""
    coordinator = _make_writable_coordinator(mock_hass)

    with patch(_TIME_MODULE) as mock_time:
        mock_time.monotonic.side_effect = [0.0, 1.0]
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


# -- ETAPendingNodeCoordinator ----------------------------------------------


def _make_pending_coordinator_with_sensors(mock_hass):
    """Return an ETAPendingNodeCoordinator with a non-empty pending_dict and mocked client."""
    config = _interval_config()
    config[PENDING_DICT] = {"sensor1": {"url": "/120/1/0/0/1234", "unit": "°C"}}
    entry = MagicMock(spec=ConfigEntry)
    entry.pref_disable_polling = False
    coordinator = ETAPendingNodeCoordinator(mock_hass, config, entry)
    mock_client = MagicMock()
    mock_client.read_values = AsyncMock(return_value=ValueBatch())
    coordinator._create_eta_client = MagicMock(return_value=mock_client)
    return coordinator


async def test_pending_coordinator_skips_update_when_paused(
    mock_hass, mock_client_session
):
    """Returns False immediately when PAUSE_COORDINATORS_START_TIMESTAMP is set and within window."""
    coordinator = _make_pending_coordinator_with_sensors(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + 10
        result = await coordinator._async_update_data()

    assert result is False
    coordinator._create_eta_client.assert_not_called()


async def test_pending_coordinator_resumes_when_pause_expires(
    mock_hass, mock_client_session
):
    """Proceeds normally once PAUSE_COORDINATORS_MAX_DURATION has elapsed."""
    coordinator = _make_pending_coordinator_with_sensors(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + PAUSE_COORDINATORS_MAX_DURATION + 1
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


async def test_pending_coordinator_proceeds_when_no_pause_set(
    mock_hass, mock_client_session
):
    """Proceeds normally when PAUSE_COORDINATORS_START_TIMESTAMP is absent from config."""
    coordinator = _make_pending_coordinator_with_sensors(mock_hass)

    await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


# -- ETAErrorUpdateCoordinator ----------------------------------------------


def _make_error_coordinator(mock_hass):
    """Return an ETAErrorUpdateCoordinator with a mocked ETA client."""
    coordinator = ETAErrorUpdateCoordinator(mock_hass, _interval_config())
    mock_client = MagicMock()
    mock_client.get_errors = AsyncMock(return_value=[])
    coordinator._create_eta_client = MagicMock(return_value=mock_client)
    return coordinator


async def test_error_coordinator_skips_update_when_paused(
    mock_hass, mock_client_session
):
    """Returns [] immediately when PAUSE_COORDINATORS_START_TIMESTAMP is set and within window."""
    coordinator = _make_error_coordinator(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + 10
        result = await coordinator._async_update_data()

    assert result == []
    coordinator._create_eta_client.assert_not_called()


async def test_error_coordinator_resumes_when_pause_expires(
    mock_hass, mock_client_session
):
    """Proceeds normally once PAUSE_COORDINATORS_MAX_DURATION has elapsed."""
    coordinator = _make_error_coordinator(mock_hass)

    start_ts = 1000.0
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = start_ts

    with patch(_TIME_MODULE) as mock_time:
        mock_time.time.return_value = start_ts + PAUSE_COORDINATORS_MAX_DURATION + 1
        await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


async def test_error_coordinator_proceeds_when_no_pause_set(
    mock_hass, mock_client_session
):
    """Proceeds normally when PAUSE_COORDINATORS_START_TIMESTAMP is absent from config."""
    coordinator = _make_error_coordinator(mock_hass)

    await coordinator._async_update_data()

    coordinator._create_eta_client.assert_called_once()


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(ExpatError("no element found"), id="empty 503 body"),
        pytest.param(ClientError("connection refused"), id="unreachable"),
    ],
)
async def test_error_coordinator_unreachable_terminal_fails_cleanly(
    mock_hass, mock_client_session, error
):
    """An unreachable terminal or an empty answer is an UpdateFailed, not a crash."""
    coordinator = _make_error_coordinator(mock_hass)
    coordinator._create_eta_client.return_value.get_errors = AsyncMock(
        side_effect=error
    )

    with pytest.raises(UpdateFailed, match="not reachable"):
        await coordinator._async_update_data()
