"""Tests for the value refresh of the entity editor (values.py and its store)."""

from datetime import timedelta

import pytest

from custom_components.eta_webservices.api import ENDPOINT_TYPE_FORCED_NUMBER
from custom_components.eta_webservices.const import (
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    FLOAT_DICT,
    PENDING_DICT,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.entity_editor.menu_tree import (
    async_load_menu_tree,
    async_save_menu_tree,
    async_save_values,
)
from custom_components.eta_webservices.entity_editor.selection import endpoint_index
from custom_components.eta_webservices.entity_editor.values import (
    display_values,
    value_request_list,
    values_outdated,
    values_time,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

TREE = [{"uri": "/40", "name": "Kessel", "children": [{"uri": "/40/1", "name": "T"}]}]


def _ep(url, unit="", value=0.0, **extra):
    return {"url": url, "unit": unit, "value": value, "friendly_name": url, **extra}


def _ago(**delta) -> str:
    return (dt_util.utcnow() - timedelta(**delta)).isoformat()


def test_value_request_list():
    """Build refresh requests with the appropriate parsing flags."""
    config = {
        FLOAT_DICT: {
            "f": _ep("/f", "°C"),
            "loadtime": _ep(
                "/loadtime", "s", endpoint_type=ENDPOINT_TYPE_FORCED_NUMBER
            ),
            "dup": _ep("/w"),
        },
        SWITCHES_DICT: {"s": _ep("/s")},
        TEXT_DICT: {"t": _ep("/t", CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT)},
        WRITABLE_DICT: {"w": _ep("/w", "°C")},
        PENDING_DICT: {"p": _ep("/p")},
    }

    assert value_request_list(config) == {
        "/f": {"force_number_handling": False},
        "/loadtime": {"force_number_handling": True},
        "/s": {"force_number_handling": False},
        "/t": {"force_string_handling": True},
        "/w": {"force_string_handling": False},
    }


def test_value_request_list_ignores_broken_data():
    """Old config versions may hold other types in the dicts."""
    assert value_request_list({FLOAT_DICT: [], TEXT_DICT: {"x": "y"}}) == {}


@pytest.mark.parametrize(
    ("stored", "outdated"),
    [
        (None, True),
        ({}, True),
        ({"last_discovery": None}, True),
        ({"last_discovery": "garbage"}, True),
        ({"last_discovery": _ago(minutes=5)}, False),
        ({"last_discovery": _ago(days=3), "values_updated_at": _ago(minutes=5)}, False),
        ({"last_discovery": _ago(minutes=5), "values_updated_at": _ago(days=3)}, False),
        (
            {"last_discovery": _ago(hours=2), "values_updated_at": _ago(minutes=31)},
            True,
        ),
        ({"last_discovery": None, "values_updated_at": _ago(hours=1)}, True),
    ],
)
def test_values_outdated(stored, outdated):
    """The newer of discovery and refresh counts, 30 minutes at most."""
    assert values_outdated(stored) is outdated


def test_values_time_takes_the_newer():
    """A discovery after the last refresh brings the newer values."""
    discovery = _ago(minutes=1)
    stored = {"last_discovery": discovery, "values_updated_at": _ago(hours=1)}

    assert values_time(stored) == dt_util.parse_datetime(discovery)


def test_display_values():
    """Whole floats are shown without decimals, everything else as it is."""
    assert display_values({"/a": 44.0, "/b": 44.5, "/c": "Ein"}) == {
        "/a": 44,
        "/b": 44.5,
        "/c": "Ein",
    }
    assert display_values(None) == {}


def test_endpoint_index_shows_refreshed_values():
    """A refreshed value replaces the value of the discovery."""
    config = {
        FLOAT_DICT: {"f": _ep("/f", "°C", 10.0), "g": _ep("/g", "°C", 1.5)},
        SWITCHES_DICT: {"s": _ep("/s", value="Aus")},
    }

    index = endpoint_index(config, {"/f": 21.0, "/s": "Ein", "/unknown": 1})

    assert index["/f"]["value"] == 21
    assert index["/g"]["value"] == 1.5
    assert index["/s"]["value"] == "Ein"
    assert "/unknown" not in index


async def test_save_values_merges(hass: HomeAssistant):
    """New values join the stored ones; a value that failed keeps its last state."""
    await async_save_menu_tree(hass, "e1", TREE, "2026-12-01T10:00:00+00:00")

    await async_save_values(hass, "e1", {"/a": 1.0, "/b": 2.0}, "2026-12-02T10:00:00")
    await async_save_values(hass, "e1", {"/b": 3.0}, "2026-12-03T10:00:00")

    stored = await async_load_menu_tree(hass, "e1")
    assert stored["values"] == {"/a": 1.0, "/b": 3.0}
    assert stored["values_updated_at"] == "2026-12-03T10:00:00"
    assert stored["tree"] == TREE
    assert stored["last_discovery"] == "2026-12-01T10:00:00+00:00"


async def test_save_values_without_tree(hass: HomeAssistant):
    """Values are only kept next to a tree."""
    await async_save_values(hass, "e1", {"/a": 1.0}, "2026-12-02T10:00:00")

    assert await async_load_menu_tree(hass, "e1") is None


async def test_new_tree_drops_values(hass: HomeAssistant):
    """After a discovery, the config values are the newer ones."""
    await async_save_menu_tree(hass, "e1", TREE, None)
    await async_save_values(hass, "e1", {"/a": 1.0}, "2026-12-02T10:00:00")

    await async_save_menu_tree(hass, "e1", TREE, "2026-12-03T10:00:00+00:00")

    stored = await async_load_menu_tree(hass, "e1")
    assert "values" not in stored
    assert "values_updated_at" not in stored
