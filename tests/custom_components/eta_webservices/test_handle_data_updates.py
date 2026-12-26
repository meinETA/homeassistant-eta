"""Tests that _handle_coordinator_update clears the entity state when the entity's
key is absent from the coordinator's data dict.

Covers every non-error entity class across sensor.py, number.py, time.py, and switch.py.
- sensor/number/time entities: _attr_native_value → None
- EtaSwitch: _attr_is_on → None
Error entities (EtaNbrErrorsSensor, EtaLatestErrorSensor) are excluded because they receive
the full error list from the coordinator rather than a value keyed by entity — the
"missing key → None" pattern does not apply to them.
"""

from datetime import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.eta_webservices.binary_sensor import EtaBinarySensor
from custom_components.eta_webservices.const import (
    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
)
from custom_components.eta_webservices.number import EtaWritableNumberSensor
from custom_components.eta_webservices.sensor import (
    EtaFloatSensor,
    EtaTextSensor,
    EtaTimeslotSensor,
)
from custom_components.eta_webservices.switch import EtaSwitch
from custom_components.eta_webservices.time import EtaTime
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

_UNIQUE_ID = "test_entity"
_URL = "/test/url/123"
_OTHER_URL = "/other/url/456"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_config():
    return {
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 9091,
        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: [],
    }


def _make_switch_endpoint(url=_URL):
    """Minimal endpoint info for EtaSwitch (valid_values must be a dict)."""
    return {
        "url": url,
        "value": True,
        "valid_values": {"on_value": 1803, "off_value": 1802},
        "friendly_name": "ETA > Test Switch",
        "unit": "",
        "endpoint_type": "DEFAULT",
    }


def _make_float_endpoint(url=_URL, unit="°C"):
    """Minimal endpoint info for read-only (non-writable) sensors."""
    return {
        "url": url,
        "value": 42.0,
        "valid_values": None,
        "friendly_name": "ETA > Test Sensor",
        "unit": unit,
        "endpoint_type": "DEFAULT",
    }


def _make_writable_endpoint(url=_URL, unit="°C"):
    """Minimal endpoint info for writable sensors (valid_values must be a dict)."""
    return {
        "url": url,
        "value": 42.0,
        "valid_values": {
            "scaled_min_value": 0.0,
            "scaled_max_value": 100.0,
            "scale_factor": 10,
            "dec_places": 1,
        },
        "friendly_name": "ETA > Test Sensor",
        "unit": unit,
        "endpoint_type": "DEFAULT",
    }


def _make_sensor_coordinator(value=42.0):
    """Coordinator keyed by URI (used by EtaCoordinatedSensorEntity subclasses)."""
    c = MagicMock()
    c.data = {_URL: value}
    return c


def _make_writable_coordinator(value=42.0):
    """Coordinator keyed by URI (used by EtaWritableSensorEntity subclasses)."""
    c = MagicMock()
    c.data = {_URL: value}
    return c


def _assert_clears_native_value(entity, coordinator, dummy_data):
    """Core assertion used by every test.

    1. Replaces coordinator.data with dummy_data (has entries, but not the entity's key).
    2. Calls _handle_coordinator_update() (patching async_write_ha_state to prevent
       HA state-machine errors when the entity isn't registered with a real platform).
    3. Asserts _attr_native_value is None.
    """
    coordinator.data = dummy_data
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_native_value is None


def _assert_preserves_native_value_when_data_empty(entity, coordinator):
    """Asserts _attr_native_value is not changed when coordinator.data is empty.

    An empty coordinator.data dict signals a failed/empty poll; the entity must
    keep its last known value rather than clearing it.
    """
    previous = entity._attr_native_value
    coordinator.data = {}
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_native_value == previous


# ---------------------------------------------------------------------------
# sensor.py — EtaFloatSensor
# ---------------------------------------------------------------------------


def test_eta_float_sensor_clears_value_when_key_missing(hass: HomeAssistant):
    """EtaFloatSensor._attr_native_value is None when its URI is absent from data."""
    coordinator = _make_sensor_coordinator(42.0)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaFloatSensor(
            _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(), coordinator
        )

    assert entity._attr_native_value is not None  # sanity: starts with a real value

    _assert_clears_native_value(entity, coordinator, {_OTHER_URL: 0.0})


def test_eta_float_sensor_preserves_value_when_data_empty(hass: HomeAssistant):
    """EtaFloatSensor retains its last value when coordinator.data is empty."""
    coordinator = _make_sensor_coordinator(42.0)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaFloatSensor(
            _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(), coordinator
        )

    assert entity._attr_native_value is not None

    _assert_preserves_native_value_when_data_empty(entity, coordinator)


# ---------------------------------------------------------------------------
# sensor.py — EtaTextSensor
# ---------------------------------------------------------------------------


def test_eta_text_sensor_clears_value_when_key_missing(hass: HomeAssistant):
    """EtaTextSensor._attr_native_value is None when its URI is absent from data."""
    coordinator = _make_sensor_coordinator("Ein")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTextSensor(
            _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(unit=""), coordinator
        )

    assert entity._attr_native_value is not None

    _assert_clears_native_value(entity, coordinator, {_OTHER_URL: "Aus"})


def test_eta_text_sensor_preserves_value_when_data_empty(hass: HomeAssistant):
    """EtaTextSensor retains its last value when coordinator.data is empty."""
    coordinator = _make_sensor_coordinator("Ein")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTextSensor(
            _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(unit=""), coordinator
        )

    assert entity._attr_native_value is not None

    _assert_preserves_native_value_when_data_empty(entity, coordinator)


# ---------------------------------------------------------------------------
# sensor.py — EtaTimeslotSensor
# ---------------------------------------------------------------------------


def test_eta_timeslot_sensor_clears_value_when_key_missing(hass: HomeAssistant):
    """EtaTimeslotSensor._attr_native_value is None when its URI is absent from data."""
    coordinator = _make_sensor_coordinator("15:00 - 16:00")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTimeslotSensor(
            _make_config(),
            hass,
            _UNIQUE_ID,
            _make_float_endpoint(unit=CUSTOM_UNIT_TIMESLOT),
            coordinator,
            should_activate_service=False,
        )

    assert entity._attr_native_value is not None

    _assert_clears_native_value(entity, coordinator, {_OTHER_URL: "09:00 - 10:00"})


def test_eta_timeslot_sensor_preserves_value_when_data_empty(hass: HomeAssistant):
    """EtaTimeslotSensor retains its last value when coordinator.data is empty."""
    coordinator = _make_sensor_coordinator("15:00 - 16:00")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTimeslotSensor(
            _make_config(),
            hass,
            _UNIQUE_ID,
            _make_float_endpoint(unit=CUSTOM_UNIT_TIMESLOT),
            coordinator,
            should_activate_service=False,
        )

    assert entity._attr_native_value is not None

    _assert_preserves_native_value_when_data_empty(entity, coordinator)


@pytest.mark.parametrize("value", ["-", "06:00 -"])
def test_eta_timeslot_sensor_displays_incomplete_value(hass: HomeAssistant, value):
    """An incomplete range is displayed as received."""
    coordinator = _make_sensor_coordinator(value)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTimeslotSensor(
            _make_config(),
            hass,
            _UNIQUE_ID,
            _make_float_endpoint(unit=CUSTOM_UNIT_TIMESLOT),
            coordinator,
            should_activate_service=False,
        )

    assert entity.native_value == value


@pytest.mark.parametrize(
    ("unit", "temperature", "minimum", "expected_payload"),
    [
        pytest.param(
            CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
            0,
            0,
            {"begin": 24, "end": 32, "value": 0},
            id="zero-temperature",
        ),
        pytest.param(
            CUSTOM_UNIT_TIMESLOT,
            None,
            0,
            {"begin": 24, "end": 32},
            id="time-only",
        ),
        pytest.param(
            CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
            0,
            5,
            None,
            id="zero-out-of-range",
        ),
    ],
)
async def test_eta_timeslot_sensor_write_payload(
    hass: HomeAssistant,
    unit,
    temperature,
    minimum,
    expected_payload,
):
    """An explicit zero is validated and written like any other temperature."""
    coordinator = _make_sensor_coordinator("06:00 - 08:00")
    coordinator.async_refresh = AsyncMock()
    endpoint = _make_writable_endpoint(unit=unit)
    endpoint["valid_values"]["scaled_min_value"] = minimum
    response = MagicMock(text=AsyncMock(return_value="<eta><success/></eta>"))
    with (
        patch("custom_components.eta_webservices.entity.async_get_clientsession"),
        patch(
            "custom_components.eta_webservices._api.api_client.APIClient.post_request",
            AsyncMock(return_value=response),
        ) as post,
    ):
        entity = EtaTimeslotSensor(
            _make_config(),
            hass,
            _UNIQUE_ID,
            endpoint,
            coordinator,
            should_activate_service=True,
        )
        if expected_payload is None:
            with pytest.raises(
                HomeAssistantError, match="Temperature value out of bounds"
            ):
                await entity.async_update_timeslot_service(
                    time(6), time(8), temperature
                )
            post.assert_not_awaited()
            coordinator.async_refresh.assert_not_awaited()
        else:
            await entity.async_update_timeslot_service(time(6), time(8), temperature)
            post.assert_awaited_once_with(f"/user/var/{_URL}", expected_payload)
            coordinator.async_refresh.assert_awaited_once()


# ---------------------------------------------------------------------------
# number.py — EtaWritableNumberSensor
# ---------------------------------------------------------------------------


def test_eta_writable_number_sensor_clears_value_when_key_missing(hass: HomeAssistant):
    """EtaWritableNumberSensor._attr_native_value is None when its URI is absent from data."""
    coordinator = _make_writable_coordinator(42.0)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaWritableNumberSensor(
            _make_config(), hass, _UNIQUE_ID, _make_writable_endpoint(), coordinator
        )

    assert entity._attr_native_value is not None

    _assert_clears_native_value(entity, coordinator, {_OTHER_URL: 0.0})


def test_eta_writable_number_sensor_preserves_value_when_data_empty(
    hass: HomeAssistant,
):
    """EtaWritableNumberSensor retains its last value when coordinator.data is empty."""
    coordinator = _make_writable_coordinator(42.0)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaWritableNumberSensor(
            _make_config(), hass, _UNIQUE_ID, _make_writable_endpoint(), coordinator
        )

    assert entity._attr_native_value is not None

    _assert_preserves_native_value_when_data_empty(entity, coordinator)


# ---------------------------------------------------------------------------
# time.py — EtaTime
# ---------------------------------------------------------------------------


def test_eta_time_clears_value_when_key_missing(hass: HomeAssistant):
    """EtaTime._attr_native_value is None when its URI is absent from data.

    EtaTime always sets _attr_native_value = time(hour=19) after its parent __init__,
    so the entity starts with a non-None value regardless of coordinator data.
    """
    coordinator = _make_writable_coordinator("19:00")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTime(
            _make_config(),
            hass,
            _UNIQUE_ID,
            _make_writable_endpoint(unit=CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT),
            coordinator,
        )

    assert entity._attr_native_value is not None  # time(hour=19) after construction

    _assert_clears_native_value(entity, coordinator, {_OTHER_URL: "00:00"})


def test_eta_time_preserves_value_when_data_empty(hass: HomeAssistant):
    """EtaTime retains its last value when coordinator.data is empty."""
    coordinator = _make_writable_coordinator("19:00")
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaTime(
            _make_config(),
            hass,
            _UNIQUE_ID,
            _make_writable_endpoint(unit=CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT),
            coordinator,
        )

    assert entity._attr_native_value is not None

    _assert_preserves_native_value_when_data_empty(entity, coordinator)


# ---------------------------------------------------------------------------
# switch.py — EtaSwitch
# ---------------------------------------------------------------------------


def test_eta_switch_clears_is_on_when_key_missing(hass: HomeAssistant):
    """EtaSwitch._attr_is_on is None when its unique_id is absent from data.

    EtaSwitch does not use the handle_data_updates pattern; it sets _attr_is_on
    directly in its own _handle_coordinator_update override.
    """
    coordinator = _make_sensor_coordinator(True)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaSwitch(
            _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
        )

    assert entity._attr_is_on is not None  # sanity: True after construction

    coordinator.data = {_OTHER_URL: True}
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_is_on is None


def test_eta_switch_preserves_is_on_when_data_empty(hass: HomeAssistant):
    """EtaSwitch retains its last value when coordinator.data is empty."""
    coordinator = _make_sensor_coordinator(True)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaSwitch(
            _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
        )

    assert entity._attr_is_on is not None  # sanity: True after construction
    previous = entity._attr_is_on

    coordinator.data = {}
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_is_on == previous


# ---------------------------------------------------------------------------
# binary_sensor.py — EtaBinarySensor
# ---------------------------------------------------------------------------


def test_eta_binary_sensor_clears_is_on_when_key_missing(hass: HomeAssistant):
    """EtaBinarySensor._attr_is_on is None when its URI is absent from data."""
    coordinator = _make_sensor_coordinator(True)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaBinarySensor(
            _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
        )

    assert entity._attr_is_on is not None  # sanity: True after construction

    coordinator.data = {_OTHER_URL: True}
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_is_on is None


def test_eta_binary_sensor_preserves_is_on_when_data_empty(hass: HomeAssistant):
    """EtaBinarySensor retains its last value when coordinator.data is empty."""
    coordinator = _make_sensor_coordinator(True)
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        entity = EtaBinarySensor(
            _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
        )

    assert entity._attr_is_on is not None  # sanity: True after construction
    previous = entity._attr_is_on

    coordinator.data = {}
    with patch.object(entity, "async_write_ha_state"):
        entity._handle_coordinator_update()
    assert entity._attr_is_on == previous


# ---------------------------------------------------------------------------
# availability: an entity is unavailable while its coordinator has no value
# for it (the coordinator keeps the last value for a few updates first)
# ---------------------------------------------------------------------------


def _entities(hass: HomeAssistant, coordinator):
    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        return [
            EtaFloatSensor(
                _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(), coordinator
            ),
            EtaTextSensor(
                _make_config(), hass, _UNIQUE_ID, _make_float_endpoint(), coordinator
            ),
            EtaWritableNumberSensor(
                _make_config(), hass, _UNIQUE_ID, _make_writable_endpoint(), coordinator
            ),
            EtaSwitch(
                _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
            ),
            EtaBinarySensor(
                _make_config(), hass, _UNIQUE_ID, _make_switch_endpoint(), coordinator
            ),
        ]


def test_entities_are_available_with_a_value(hass: HomeAssistant):
    """An entity whose value the coordinator has is available."""
    coordinator = _make_sensor_coordinator(True)
    coordinator.last_update_success = True
    for entity in _entities(hass, coordinator):
        assert entity.available, type(entity).__name__


def test_entities_are_unavailable_without_a_value(hass: HomeAssistant):
    """An entity whose value the coordinator left out is unavailable."""
    coordinator = _make_sensor_coordinator(True)
    coordinator.last_update_success = True
    entities = _entities(hass, coordinator)
    coordinator.data = {_OTHER_URL: 1.0}
    for entity in entities:
        assert not entity.available, type(entity).__name__


def test_entities_are_unavailable_after_a_failed_update(hass: HomeAssistant):
    """A failed coordinator update still makes the entities unavailable."""
    coordinator = _make_sensor_coordinator(True)
    coordinator.last_update_success = False
    for entity in _entities(hass, coordinator):
        assert not entity.available, type(entity).__name__
