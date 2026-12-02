"""Unit tests for EtaTime."""

from datetime import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.eta_webservices.const import (
    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
)
from custom_components.eta_webservices.time import EtaTime
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_URL = "/user/var/12345"


def _make_endpoint_info(url=_URL, value="19:00", min_minutes=0, max_minutes=1439):
    return {
        "url": url,
        "value": value,
        "valid_values": {
            "scaled_min_value": float(min_minutes),
            "scaled_max_value": float(max_minutes),
            "scale_factor": 1,
            "dec_places": 0,
        },
        "friendly_name": "ETA > Heating Start Time",
        "unit": CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
        "endpoint_type": "DEFAULT",
    }


def _make_config():
    return {
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 9091,
        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: [],
    }


def _make_coordinator(url=_URL, value="19:00"):
    coordinator = MagicMock()
    coordinator.data = {url: value}
    return coordinator


@pytest.fixture
def make_time_entity(hass: HomeAssistant):
    """Factory that builds an EtaTime entity with a mocked HTTP session."""

    def _make(endpoint_info=None, coordinator=None):
        endpoint_info = endpoint_info or _make_endpoint_info()
        coordinator = coordinator or _make_coordinator(endpoint_info["url"])
        with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
            return EtaTime(
                _make_config(), hass, "test_time_entity", endpoint_info, coordinator
            )

    return _make


# ---------------------------------------------------------------------------
# Valid values
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("00:00", time(hour=0, minute=0)),
        ("19:00", time(hour=19, minute=0)),
        ("23:59", time(hour=23, minute=59)),
        ("07:05", time(hour=7, minute=5)),
        ("12", time(hour=12)),  # fromisoformat also accepts a bare hour
    ],
)
def test_valid_values_are_parsed(make_time_entity, raw_value, expected):
    """Well-formed `HH:MM` strings must be parsed into the corresponding time object."""
    entity = make_time_entity()

    entity.handle_data_updates(raw_value)

    assert entity._attr_native_value == expected


# ---------------------------------------------------------------------------
# Invalid values
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_value",
    [
        "",
        "xxx",
    ],
)
def test_invalid_values_are_handled_silently(make_time_entity, raw_value):
    """Malformed values must not raise; the entity should fall back to None."""
    entity = make_time_entity()

    entity.handle_data_updates(raw_value)

    assert entity._attr_native_value is None


# ---------------------------------------------------------------------------
# Writing values
# ---------------------------------------------------------------------------


def _mock_eta_client(entity):
    """Replace the ETA client and coordinator refresh of the entity with mocks."""
    eta_client = MagicMock()
    eta_client.write_endpoint = AsyncMock(return_value=True)
    entity._create_eta_client = MagicMock(return_value=eta_client)
    entity.coordinator.async_refresh = AsyncMock()
    return eta_client


@pytest.mark.parametrize(
    ("min_minutes", "max_minutes", "value", "expected_raw_value"),
    [
        (0, 1439, time(hour=0, minute=0), 0),
        (0, 1439, time(hour=23, minute=59), 1439),
        # restricted ranges, e.g. Solar > Startfunktion > Beginn / Ende
        (0, 1200, time(hour=20, minute=0), 1200),
        (360, 1440, time(hour=6, minute=0), 360),
        (360, 1440, time(hour=23, minute=59), 1439),
    ],
)
@pytest.mark.asyncio
async def test_set_value_within_valid_range(
    make_time_entity, min_minutes, max_minutes, value, expected_raw_value
):
    """Times within the valid range must be written as minutes since midnight."""
    entity = make_time_entity(
        _make_endpoint_info(min_minutes=min_minutes, max_minutes=max_minutes)
    )
    eta_client = _mock_eta_client(entity)

    await entity.async_set_value(value)

    eta_client.write_endpoint.assert_awaited_once_with(_URL, expected_raw_value)
    entity.coordinator.async_refresh.assert_awaited_once()


@pytest.mark.parametrize(
    ("min_minutes", "max_minutes", "value", "expected_message"),
    [
        (0, 1200, time(hour=20, minute=1), "between 00:00 and 20:00"),
        (0, 1200, time(hour=23, minute=59), "between 00:00 and 20:00"),
        (360, 1440, time(hour=5, minute=59), "between 06:00 and 24:00"),
        (360, 1440, time(hour=0, minute=0), "between 06:00 and 24:00"),
    ],
)
@pytest.mark.asyncio
async def test_set_value_outside_valid_range_raises(
    make_time_entity, min_minutes, max_minutes, value, expected_message
):
    """Times outside the valid range of the endpoint must be rejected without writing."""
    entity = make_time_entity(
        _make_endpoint_info(min_minutes=min_minutes, max_minutes=max_minutes)
    )
    eta_client = _mock_eta_client(entity)

    with pytest.raises(HomeAssistantError, match=expected_message):
        await entity.async_set_value(value)

    eta_client.write_endpoint.assert_not_awaited()
