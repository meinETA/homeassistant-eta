"""Tests for the rediscovery started from the entity editor."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices.const import (
    BACKGROUND_DISCOVERY,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
    DOMAIN,
    FLOAT_DICT,
    PAUSE_COORDINATORS_START_TIMESTAMP,
    PENDING_DICT,
    READ_ONLY,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.discovery import DiscoveryResult
from custom_components.eta_webservices.entity_editor import values as values_module
from custom_components.eta_webservices.entity_editor.menu_tree import (
    async_load_menu_tree,
    async_save_menu_tree,
    async_save_values,
)
from custom_components.eta_webservices.entity_editor.rediscovery import (
    async_announce_result,
    async_start_rediscovery,
    handle_deleted_sensors,
    handle_new_sensors,
    merge_discovery,
    rediscovery_running,
    rediscovery_signal,
    update_values_from_discovery,
    verify_pending_sensors,
)
from custom_components.eta_webservices.entity_editor.websocket import (
    async_register_commands,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

DICTS = (FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT, PENDING_DICT)
CHOSEN = (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CHOSEN_PENDING_SENSORS,
)
PROGRESS_INTERVAL = "custom_components.eta_webservices.utils.progress.PROGRESS_INTERVAL"
KEEP_RESPONSES = "custom_components.eta_webservices.entity_editor.rediscovery.async_keep_discovery_responses"
DISCOVER = "custom_components.eta_webservices.entity_editor.rediscovery.async_discover_endpoints"
NOTIFICATION = "custom_components.eta_webservices.entity_editor.rediscovery.persistent_notification"
RAW_START = (
    "custom_components.eta_webservices.entity_editor.rediscovery."
    "async_start_raw_data_collection"
)
RAW_CANCEL = (
    "custom_components.eta_webservices.entity_editor.rediscovery."
    "async_cancel_raw_data_collection"
)
TREE = [{"uri": "/40", "name": "Kessel", "children": [{"uri": "/40/1", "name": "T"}]}]


def _ep(url="/uri", value=42.0, unit="°C", name="Test sensor"):
    return {
        "url": url,
        "unit": unit,
        "value": value,
        "endpoint_type": "DEFAULT",
        "friendly_name": name,
        "valid_values": None,
    }


def _data(**overrides):
    data = {key: {} for key in DICTS}
    data.update({key: [] for key in CHOSEN})
    data.update(overrides)
    return data


def _new(**overrides):
    new = {key: {} for key in DICTS}
    new.update(overrides)
    return new


# ---------------------------------------------------------------------------
# merge functions
# ---------------------------------------------------------------------------


def test_verify_pending_sensors():
    """Pending values that are regular sensors already go back to the sensors."""
    current = {"p1": _ep("/p1"), "p2": _ep("/p2")}
    new_pending = {"p1": _ep("/p1"), "p2": _ep("/p2"), "p3": _ep("/p3")}
    new_float = {}

    assert verify_pending_sensors(new_pending, new_float, current) == 2
    assert list(new_pending) == ["p3"]
    assert new_float["p1"] is current["p1"]
    assert verify_pending_sensors({"x": _ep()}, {}, {}) == 0


def test_handle_new_sensors():
    """Unknown values are added in their category; known ones stay."""
    existing = _ep("/f1")
    data = _data(**{FLOAT_DICT: {"f1": existing}})
    new = _new(
        **{
            FLOAT_DICT: {"f1": _ep("/f1"), "f2": _ep("/f2")},
            SWITCHES_DICT: {"s1": _ep("/s1")},
            PENDING_DICT: {"p1": _ep("/p1")},
        }
    )

    added = handle_new_sensors(data, new)

    assert set(added) == {"f2", "s1", "p1"}
    assert data[FLOAT_DICT]["f1"] is existing
    assert "s1" in data[SWITCHES_DICT]
    assert "p1" in data[PENDING_DICT]


def test_handle_deleted_sensors():
    """Missing values leave dicts and chosen lists; moved ones are told apart."""
    gone = _ep("/gone")
    data = _data(
        **{
            FLOAT_DICT: {"gone": gone, "kept": _ep("/kept"), "moved": _ep("/m")},
            PENDING_DICT: {"p1": _ep("/p1")},
            CHOSEN_FLOAT_SENSORS: ["gone", "kept", "moved"],
            CHOSEN_PENDING_SENSORS: ["p1"],
        }
    )
    new = _new(**{FLOAT_DICT: {"kept": _ep("/kept")}, SWITCHES_DICT: {"moved": _ep()}})

    unavailable, moved = handle_deleted_sensors(data, new)

    assert set(unavailable) == {"gone", "p1"}
    assert unavailable["gone"]["old_category"] == FLOAT_DICT
    assert moved["moved"]["old_category"] == FLOAT_DICT
    assert moved["moved"]["new_category"] == SWITCHES_DICT
    assert list(data[FLOAT_DICT]) == ["kept"]
    assert data[CHOSEN_FLOAT_SENSORS] == ["kept"]
    assert data[PENDING_DICT] == {}
    assert data[CHOSEN_PENDING_SENSORS] == []
    # the stored endpoint is not changed
    assert "old_category" not in gone


def test_update_values_from_discovery():
    """Stored values get the metadata and value of the discovery."""
    data = _data(
        **{
            FLOAT_DICT: {"f1": _ep("/f1", 0.0)},
            TEXT_DICT: {"t1": _ep("/t1", "alt")},
            WRITABLE_DICT: {"w1": _ep("/w1", 1.0)},
        }
    )
    new = _new(
        **{
            FLOAT_DICT: {"f1": _ep("/f1", 99.0)},
            TEXT_DICT: {"t1": _ep("/t1", "neu")},
        }
    )

    update_values_from_discovery(data, new)

    assert data[FLOAT_DICT]["f1"]["value"] == 99.0
    assert data[TEXT_DICT]["t1"]["value"] == "neu"
    # not found again: untouched (handle_deleted_sensors removes those first)
    assert data[WRITABLE_DICT]["w1"]["value"] == 1.0


def test_merge_discovery_keeps_unread_values():
    """Values the discovery could not read are kept unchanged and stay chosen."""
    config = _data(
        **{
            FLOAT_DICT: {
                "f1": _ep("/f1", 1.0),
                "unread": _ep("/unread", 5.0),
                "gone": _ep("/gone"),
            },
            WRITABLE_DICT: {"unread_writable": _ep("/unread", 5.0)},
            CHOSEN_FLOAT_SENSORS: ["f1", "unread", "gone"],
            CHOSEN_WRITABLE_SENSORS: ["unread_writable"],
        }
    )
    new = _new(**{FLOAT_DICT: {"f1": _ep("/f1", 2.0)}})

    merged, counts = merge_discovery(config, new, {"/unread"})

    # endpoints, not stored values: "/unread" holds two of them
    assert counts == {"added": 0, "removed": 1, "moved": 0, "unread": 1}
    assert merged[FLOAT_DICT] == {"f1": _ep("/f1", 2.0), "unread": _ep("/unread", 5.0)}
    assert merged[WRITABLE_DICT] == {"unread_writable": _ep("/unread", 5.0)}
    assert merged[CHOSEN_FLOAT_SENSORS] == ["f1", "unread"]
    assert merged[CHOSEN_WRITABLE_SENSORS] == ["unread_writable"]


def test_merge_discovery_keeps_values_still_in_the_menu():
    """A value that is only "xxx" at the moment stays as it is, chosen or not."""
    config = _data(
        **{
            FLOAT_DICT: {
                "power": _ep("/power", 4.5, "kW"),
                "not_chosen": _ep("/not_chosen"),
                "gone": _ep("/gone"),
                "to_text": _ep("/to_text"),
            },
            WRITABLE_DICT: {
                "limit_writable": _ep("/limit"),
                "read_only_now_writable": _ep("/ro"),
            },
            CHOSEN_FLOAT_SENSORS: ["power", "gone", "to_text"],
            CHOSEN_WRITABLE_SENSORS: ["limit_writable", "read_only_now_writable"],
        }
    )
    new = _new(
        **{
            FLOAT_DICT: {"read_only_now": _ep("/ro")},
            TEXT_DICT: {"to_text": _ep("/to_text", "Ein")},
        }
    )
    menu = {"/power", "/not_chosen", "/to_text", "/limit", "/ro"}

    merged, counts = merge_discovery(config, new, menu_uris=menu)

    # not in the menu or found in another form: handled as before
    assert merged[FLOAT_DICT] == {
        "power": _ep("/power", 4.5, "kW"),
        "not_chosen": _ep("/not_chosen"),
        "read_only_now": _ep("/ro"),
    }
    assert merged[CHOSEN_FLOAT_SENSORS] == ["power"]
    assert merged[CHOSEN_TEXT_SENSORS] == ["to_text"]
    assert list(merged[WRITABLE_DICT]) == ["limit_writable"]
    assert merged[CHOSEN_WRITABLE_SENSORS] == ["limit_writable"]
    assert counts == {"added": 1, "removed": 2, "moved": 1, "unread": 0}


def test_merge_discovery():
    """New values unselected, gone ones removed, moved ones keep their selection."""
    config = _data(
        **{
            FLOAT_DICT: {
                "f1": _ep("/f1", 1.0),
                "gone": _ep("/gone"),
                "to_switch": _ep("/ts"),
                "unchosen_move": _ep("/um"),
            },
            PENDING_DICT: {"p1": _ep("/p1")},
            CHOSEN_FLOAT_SENSORS: ["f1", "gone", "to_switch"],
            CHOSEN_PENDING_SENSORS: ["p1"],
        }
    )
    new = _new(
        **{
            FLOAT_DICT: {"f1": _ep("/f1", 2.0), "new": _ep("/new"), "p1": _ep("/p1")},
            SWITCHES_DICT: {"to_switch": _ep("/ts"), "unchosen_move": _ep("/um")},
        }
    )

    merged, counts = merge_discovery(config, new)

    assert counts == {"added": 1, "removed": 1, "moved": 3, "unread": 0}
    assert set(merged[FLOAT_DICT]) == {"f1", "new", "p1"}
    assert merged[FLOAT_DICT]["f1"]["value"] == 2.0
    assert set(merged[SWITCHES_DICT]) == {"to_switch", "unchosen_move"}
    assert merged[PENDING_DICT] == {}
    # the pending value became a sensor and stays chosen
    assert sorted(merged[CHOSEN_FLOAT_SENSORS]) == ["f1", "p1"]
    assert merged[CHOSEN_SWITCHES] == ["to_switch"]
    assert merged[CHOSEN_PENDING_SENSORS] == []
    # config is not changed
    assert "gone" in config[FLOAT_DICT]
    assert config[CHOSEN_FLOAT_SENSORS] == ["f1", "gone", "to_switch"]


def test_merge_discovery_read_only():
    """Read-only mode keeps no writable entity chosen."""
    config = _data(
        **{
            WRITABLE_DICT: {"w1": _ep("/w1")},
            CHOSEN_WRITABLE_SENSORS: ["w1"],
            READ_ONLY: True,
        }
    )

    merged, _counts = merge_discovery(config, _new(**{WRITABLE_DICT: {"w1": _ep()}}))

    assert merged[CHOSEN_WRITABLE_SENSORS] == []


def test_merge_discovery_old_config_types():
    """Dicts of old config versions with other types count as empty."""
    config = _data(**{WRITABLE_DICT: []})

    merged, counts = merge_discovery(config, _new(**{WRITABLE_DICT: {"w": _ep()}}))

    assert counts["added"] == 1
    assert merged[CHOSEN_WRITABLE_SENSORS] == []


# ---------------------------------------------------------------------------
# background task
# ---------------------------------------------------------------------------


@pytest.fixture
async def entry(hass: HomeAssistant):
    """An entry with a few values, loaded (runtime config) and with a tree."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={
            CONF_HOST: "1.2.3.4",
            CONF_PORT: 8080,
            **_data(
                **{
                    FLOAT_DICT: {"f1": _ep("/f1", 1.0), "gone": _ep("/gone")},
                    CHOSEN_FLOAT_SENSORS: ["f1", "gone"],
                }
            ),
        },
        options={UPDATE_INTERVAL: 60},
    )
    entry.add_to_hass(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        **entry.data,
        REQUEST_SEMAPHORE: asyncio.Semaphore(1),
    }
    await async_save_menu_tree(hass, entry.entry_id, TREE, "2026-12-01T10:00:00+00:00")
    async_register_commands(hass)
    return entry


RAW_RESPONSES = {"/user/menu": "<menu/>", "/user/var//40/1": "<value/>"}


def _result(**dicts):
    return DiscoveryResult(
        dicts=_new(**dicts),
        menu_tree=TREE,
        is_new_api=True,
        finished_at="2026-12-03T12:00:00+00:00",
        raw_responses=dict(RAW_RESPONSES),
    )


def _events(hass, entry):
    events = []

    @callback
    def collect(event):
        events.append(event)

    async_dispatcher_connect(hass, rediscovery_signal(entry.entry_id), collect)
    return events


async def test_rediscovery_merges_and_announces_after_setup(hass: HomeAssistant, entry):
    """The merged data go to the options; the result follows the next setup."""
    await async_save_values(hass, entry.entry_id, {"/f1": 5.0}, "2026-12-02T10:00:00")
    events = _events(hass, entry)

    async def discover(hass, config, progress_callback):
        progress_callback("start", 0.05)
        progress_callback("half", 0.55)
        progress_callback("half again", 0.58)
        progress_callback("done", 1.0)
        return _result(**{FLOAT_DICT: {"f1": _ep("/f1", 2.0), "new": _ep("/new")}})

    def keep(hass_, entry_id, responses):
        # before the update of the entry (and its reload)
        assert entry_id == entry.entry_id
        assert responses == RAW_RESPONSES
        assert "new" not in entry.options.get(FLOAT_DICT, {})
        kept.append(responses)

    kept = []
    with (
        patch(DISCOVER, side_effect=discover),
        patch(KEEP_RESPONSES, side_effect=keep),
        patch(RAW_CANCEL) as raw_cancel,
        patch(RAW_START, AsyncMock()) as raw_start,
        patch(NOTIFICATION) as notification,
        # every progress step at once (the interval itself: test_progress.py)
        patch(PROGRESS_INTERVAL, 0),
    ):
        assert async_start_rediscovery(hass, entry, hass.data[DOMAIN][entry.entry_id])
        assert rediscovery_running(hass, entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)

    # the raw data are collected again after the reload (setup), not by the task
    raw_cancel.assert_called_once_with(hass, entry.entry_id)
    raw_start.assert_not_called()
    assert len(kept) == 1
    notification.async_create.assert_called_once()
    message = notification.async_create.call_args.args[1]
    assert "New: 1" in message
    assert "Moved to another category: 0" in message
    assert "No longer available: 1" in message
    assert "Could not be read (terminal not reachable): 0" in message
    assert "kept unchanged" not in message
    assert notification.async_create.call_args.kwargs == {
        "title": "ETA: entity discovery",
        "notification_id": f"{DOMAIN}_discovery_{entry.entry_id}",
    }
    assert events == [
        {"rediscovery": "running", "progress": 0},
        {"rediscovery": "running", "progress": 5},
        {"rediscovery": "running", "progress": 55},
        {"rediscovery": "running", "progress": 58},
        {"rediscovery": "running", "progress": 100},
    ]
    assert not rediscovery_running(hass, entry.entry_id)
    assert entry.options[UPDATE_INTERVAL] == 60
    assert set(entry.options[FLOAT_DICT]) == {"f1", "new"}
    assert entry.options[CHOSEN_FLOAT_SENSORS] == ["f1"]
    stored = await async_load_menu_tree(hass, entry.entry_id)
    assert stored["last_discovery"] == "2026-12-03T12:00:00+00:00"
    assert "values" not in stored

    async_announce_result(hass, entry)
    assert events[-1] == {
        "rediscovery": "finished",
        "added": 1,
        "removed": 1,
        "moved": 0,
        "unread": 0,
    }
    # only once
    async_announce_result(hass, entry)
    assert len(events) == 6


async def test_rediscovery_keeps_unread_values(hass: HomeAssistant, entry):
    """A value which could not be read stays chosen; the result counts it."""
    events = _events(hass, entry)

    async def discover(hass, config, progress_callback):
        result = _result(**{FLOAT_DICT: {"f1": _ep("/f1", 2.0)}})
        result.unread_uris = {"/gone"}
        return result

    with (
        patch(DISCOVER, side_effect=discover),
        patch(KEEP_RESPONSES),
        patch(RAW_CANCEL),
        patch(RAW_START, AsyncMock()),
        patch(NOTIFICATION) as notification,
    ):
        assert async_start_rediscovery(hass, entry, hass.data[DOMAIN][entry.entry_id])
        await hass.async_block_till_done(wait_background_tasks=True)

    message = notification.async_create.call_args.args[1]
    assert "No longer available: 0" in message
    assert "Could not be read (terminal not reachable): 1" in message
    assert "kept unchanged" in message
    assert set(entry.options[FLOAT_DICT]) == {"f1", "gone"}
    assert entry.options[CHOSEN_FLOAT_SENSORS] == ["f1", "gone"]
    async_announce_result(hass, entry)
    assert events[-1] == {
        "rediscovery": "finished",
        "added": 0,
        "removed": 0,
        "moved": 0,
        "unread": 1,
    }


async def test_rediscovery_keeps_chosen_value_without_value(hass: HomeAssistant, entry):
    """The menu of the discovery decides whether a chosen value is gone."""

    async def discover(hass, config, progress_callback):
        result = _result(**{FLOAT_DICT: {"f1": _ep("/f1", 2.0)}})
        result.menu_tree = [{"uri": "/gone", "name": "Angeforderte Leistung"}]
        return result

    with (
        patch(DISCOVER, side_effect=discover),
        patch(KEEP_RESPONSES),
        patch(RAW_CANCEL),
        patch(RAW_START, AsyncMock()),
        patch(NOTIFICATION) as notification,
    ):
        assert async_start_rediscovery(hass, entry, hass.data[DOMAIN][entry.entry_id])
        await hass.async_block_till_done(wait_background_tasks=True)

    assert "No longer available: 0" in notification.async_create.call_args.args[1]
    assert entry.options[CHOSEN_FLOAT_SENSORS] == ["f1", "gone"]


async def test_rediscovery_without_changes_announces_at_once(
    hass: HomeAssistant, entry
):
    """No change means no reload, so the result is sent right away.

    It comes after the rediscovery is no longer running: the editor loads the
    tree again on "finished" and would stay locked otherwise.
    """
    hass.config_entries.async_update_entry(
        entry,
        options={
            UPDATE_INTERVAL: 60,
            **{key: entry.data[key] for key in (*DICTS, *CHOSEN)},
        },
    )
    events = _events(hass, entry)
    running_when_finished = []

    @callback
    def check(event):
        if event.get("rediscovery") == "finished":
            running_when_finished.append(rediscovery_running(hass, entry.entry_id))

    async_dispatcher_connect(hass, rediscovery_signal(entry.entry_id), check)

    async def raw_start(*_args):
        # the store loads of the real one: the editor may ask meanwhile
        await asyncio.sleep(0)
        assert not any(e.get("rediscovery") == "finished" for e in events)

    runtime = hass.data[DOMAIN][entry.entry_id]
    with (
        patch(
            DISCOVER,
            AsyncMock(
                return_value=_result(**{FLOAT_DICT: dict(entry.data[FLOAT_DICT])})
            ),
        ),
        patch(RAW_START, AsyncMock(side_effect=raw_start)) as raw_start,
    ):
        async_start_rediscovery(hass, entry, runtime)
        await hass.async_block_till_done(wait_background_tasks=True)

    # no reload, so no setup that would start the raw data collection
    raw_start.assert_awaited_once_with(hass, entry, runtime)

    assert events[-1] == {
        "rediscovery": "finished",
        "added": 0,
        "removed": 0,
        "moved": 0,
        "unread": 0,
    }
    assert running_when_finished == [False]


@pytest.mark.parametrize(
    ("prior_unit", "prior_value"),
    [
        pytest.param("°C", 21.0, id="reclassified"),
        pytest.param(
            CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE, "06:00 - 08:00 21", id="unchanged"
        ),
    ],
)
async def test_rediscovery_removes_stale_timeslot_numbers(
    hass: HomeAssistant, entry, prior_unit, prior_value
):
    """Only freshly discovered writable timeslots lose their old number entries."""
    slot_id = "slot_writable"
    unread_id = "unread_writable"
    number_id = "temperature_writable"
    other_id = "other_writable"
    writable = {
        slot_id: _ep("/slot", prior_value, prior_unit),
        unread_id: _ep("/unread", "06:00 - 08:00", CUSTOM_UNIT_TIMESLOT),
        number_id: _ep("/temperature", 45.0, "°C"),
        other_id: _ep("/other", "06:00 - 08:00", CUSTOM_UNIT_TIMESLOT),
    }
    floats = dict(entry.data[FLOAT_DICT])
    hass.config_entries.async_update_entry(
        entry,
        options={
            UPDATE_INTERVAL: 60,
            **_data(
                **{
                    FLOAT_DICT: floats,
                    CHOSEN_FLOAT_SENSORS: entry.data[CHOSEN_FLOAT_SENSORS],
                    WRITABLE_DICT: writable,
                    CHOSEN_WRITABLE_SENSORS: [slot_id, unread_id, number_id],
                }
            ),
        },
    )
    other_entry = MockConfigEntry(domain=DOMAIN)
    other_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    stale = registry.async_get_or_create("number", DOMAIN, slot_id, config_entry=entry)
    replacement = registry.async_get_or_create(
        "sensor", DOMAIN, slot_id, config_entry=entry
    )
    unread = registry.async_get_or_create(
        "number", DOMAIN, unread_id, config_entry=entry
    )
    ordinary = registry.async_get_or_create(
        "number", DOMAIN, number_id, config_entry=entry
    )
    other = registry.async_get_or_create(
        "number", DOMAIN, other_id, config_entry=other_entry
    )
    result = _result(
        **{
            FLOAT_DICT: floats,
            WRITABLE_DICT: {
                slot_id: _ep(
                    "/slot", "06:00 - 08:00 21", CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
                ),
                number_id: writable[number_id],
                other_id: writable[other_id],
            },
        }
    )
    result.unread_uris = {"/unread"}

    with (
        patch(DISCOVER, AsyncMock(return_value=result)),
        patch(RAW_START, AsyncMock()) as raw_start,
    ):
        assert async_start_rediscovery(hass, entry, hass.data[DOMAIN][entry.entry_id])
        await hass.async_block_till_done(wait_background_tasks=True)

    assert registry.async_get(stale.entity_id) is None
    for kept in (replacement, unread, ordinary, other):
        assert registry.async_get(kept.entity_id) is not None
    assert entry.options[CHOSEN_WRITABLE_SENSORS] == [slot_id, unread_id, number_id]
    assert (
        entry.options[WRITABLE_DICT][slot_id]["unit"]
        == CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
    )
    if prior_unit == CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE:
        raw_start.assert_awaited_once()
    else:
        raw_start.assert_not_awaited()


async def test_rediscovery_failed(hass: HomeAssistant, entry):
    """A failed discovery keeps everything as it was."""
    events = _events(hass, entry)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            WRITABLE_DICT: {
                "slot": _ep("/slot", "06:00 - 08:00", CUSTOM_UNIT_TIMESLOT)
            },
            CHOSEN_WRITABLE_SENSORS: ["slot"],
        },
    )
    options = dict(entry.options)
    registry = er.async_get(hass)
    stale = registry.async_get_or_create("number", DOMAIN, "slot", config_entry=entry)

    with (
        patch(DISCOVER, AsyncMock(side_effect=OSError("offline"))),
        patch(NOTIFICATION) as notification,
    ):
        async_start_rediscovery(hass, entry, hass.data[DOMAIN][entry.entry_id])
        await hass.async_block_till_done(wait_background_tasks=True)

    notification.async_create.assert_called_once()
    message = notification.async_create.call_args.args[1]
    assert "failed" in message
    assert "finished" not in message
    assert notification.async_create.call_args.kwargs == {
        "title": "ETA: entity discovery",
        "notification_id": f"{DOMAIN}_discovery_{entry.entry_id}",
    }
    assert events[-1] == {"rediscovery": "failed"}
    assert dict(entry.options) == options
    assert registry.async_get(stale.entity_id) is not None
    assert not rediscovery_running(hass, entry.entry_id)
    async_announce_result(hass, entry)
    assert events[-1] == {"rediscovery": "failed"}


async def test_rediscovery_runs_once(hass: HomeAssistant, entry):
    """A second start while one runs is refused."""
    release = asyncio.Event()

    async def slow(hass, config, progress_callback):
        await release.wait()
        return _result()

    runtime = hass.data[DOMAIN][entry.entry_id]
    with patch(DISCOVER, side_effect=slow) as discover:
        assert async_start_rediscovery(hass, entry, runtime)
        await asyncio.sleep(0)
        assert not async_start_rediscovery(hass, entry, runtime)
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)

    assert discover.call_count == 1


async def test_rediscovery_cancels_value_refresh(hass: HomeAssistant, entry):
    """The rediscovery brings fresh values, so a running refresh stops."""
    release = asyncio.Event()

    async def slow_values(sensor_list):
        await release.wait()
        return {}

    runtime = hass.data[DOMAIN][entry.entry_id]
    with (
        patch.object(values_module.EtaAPI, "get_all_data", side_effect=slow_values),
        patch(DISCOVER, AsyncMock(return_value=_result())),
    ):
        values_module.async_start_value_refresh(hass, entry, runtime, None)
        await asyncio.sleep(0)
        assert values_module.value_refresh_running(hass, entry.entry_id)
        async_start_rediscovery(hass, entry, runtime)
        assert not values_module.value_refresh_running(hass, entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)


async def test_rediscovery_pauses_coordinators(hass: HomeAssistant, entry):
    """The real discovery helper pauses the coordinators and clears the pause."""
    runtime = hass.data[DOMAIN][entry.entry_id]
    seen = []

    async def get_all_sensors(*args, **kwargs):
        seen.append(runtime.get(PAUSE_COORDINATORS_START_TIMESTAMP))
        raise OSError("offline")

    with patch(
        "custom_components.eta_webservices.discovery.EtaAPI.get_all_sensors",
        side_effect=get_all_sensors,
    ):
        async_start_rediscovery(hass, entry, runtime)
        await hass.async_block_till_done(wait_background_tasks=True)

    assert seen[0] is not None
    assert runtime[PAUSE_COORDINATORS_START_TIMESTAMP] is None


# ---------------------------------------------------------------------------
# websocket
# ---------------------------------------------------------------------------


async def _call(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_ws_rediscover(hass: HomeAssistant, hass_ws_client, entry):
    """Starting works once; tree, save and subscription know about it."""
    release = asyncio.Event()

    async def slow(hass, config, progress_callback):
        await release.wait()
        return _result(**{FLOAT_DICT: {"f1": _ep("/f1")}})

    client = await hass_ws_client(hass)
    with (
        patch(DISCOVER, side_effect=slow),
        patch.object(values_module.EtaAPI, "get_all_data", AsyncMock()) as get_data,
    ):
        res = await _call(
            client, type=f"{DOMAIN}/entity_rediscover", entry_id=entry.entry_id
        )
        assert res["success"], res
        assert res["result"] == {}

        res = await _call(
            client, type=f"{DOMAIN}/entity_rediscover", entry_id=entry.entry_id
        )
        assert res["error"]["code"] == "rediscovery_running"

        res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)
        assert res["result"]["rediscovering"] is True

        res = await _call(
            client,
            type=f"{DOMAIN}/entity_selection/save",
            entry_id=entry.entry_id,
            selection={},
            read_only=False,
        )
        assert res["error"]["code"] == "rediscovery_running"

        res = await _call(
            client, type=f"{DOMAIN}/entity_values/subscribe", entry_id=entry.entry_id
        )
        assert res["success"]
        sub_id = res["id"]
        msg = await client.receive_json()
        assert msg["event"] == {"rediscovery": "running", "progress": 0}
        msg = await client.receive_json()
        # outdated values, but no refresh during a rediscovery
        assert msg["event"]["refreshing"] is False
        get_data.assert_not_called()

        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)

    async_announce_result(hass, entry)
    msg = await client.receive_json()
    assert msg["id"] == sub_id
    assert msg["event"] == {
        "rediscovery": "finished",
        "added": 0,
        "removed": 1,
        "moved": 0,
        "unread": 0,
    }

    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)
    assert res["result"]["rediscovering"] is False


async def test_ws_rediscover_errors(
    hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, entry
):
    """No rediscovery during the initial discovery, unloaded, or for non-admins."""
    client = await hass_ws_client(hass)
    msg = {"type": f"{DOMAIN}/entity_rediscover", "entry_id": entry.entry_id}

    user = await hass_ws_client(hass, hass_read_only_access_token)
    res = await _call(user, **msg)
    assert res["error"]["code"] == "unauthorized"

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, BACKGROUND_DISCOVERY: True}
    )
    res = await _call(client, **msg)
    assert res["error"]["code"] == "discovery_running"

    hass.data[DOMAIN].pop(entry.entry_id)
    res = await _call(client, **msg)
    assert res["error"]["code"] == "not_loaded"
