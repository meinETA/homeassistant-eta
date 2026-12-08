"""Tests for the collection of the raw ETA API data (after every discovery)."""

import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from custom_components.eta_webservices.const import DOMAIN, INSTANCE_UUID
from custom_components.eta_webservices.utils import raw_data
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError

UUID = "1234-uuid"
CONFIG = {CONF_HOST: "1.2.3.4", CONF_PORT: 8080, INSTANCE_UUID: UUID}
RESPONSES = {"/user/menu": "<menu/>", "/user/var//120/1": "<value/>"}


def _store(stored=None):
    store = Mock()
    store.async_load = AsyncMock(return_value=stored)
    store.async_save = AsyncMock()
    store.async_remove = AsyncMock()
    return store


def _entry():
    entry = MagicMock()
    entry.entry_id = "entry1"
    entry.title = "ETA Boiler"
    return entry


def _hass():
    hass = MagicMock()
    hass.config.language = "en"
    hass.data = {}
    return hass


COLLECTED = "2026-12-01T10:00:00+00:00"


def _tree(last_discovery):
    return patch.object(
        raw_data,
        "async_load_menu_tree",
        AsyncMock(
            return_value=None
            if last_discovery is False
            else {"tree": [], "last_discovery": last_discovery}
        ),
    )


@pytest.mark.parametrize(
    ("stored", "last_discovery"),
    [
        ({"version": 1, "collected_at": COLLECTED}, False),  # no tree
        ({"version": 1, "collected_at": COLLECTED}, None),  # discovery time unknown
        ({"version": 1}, None),
        ({"version": 1, "collected_at": COLLECTED}, "2026-11-30T10:00:00+00:00"),
        ({"version": 1, "collected_at": COLLECTED}, COLLECTED),
    ],
)
async def test_start_skips_collection_if_current(stored, last_discovery):
    """No background task is started if the stored data are not outdated."""
    entry = _entry()
    with (
        patch.object(raw_data, "_store", return_value=_store(stored)),
        _tree(last_discovery),
    ):
        await raw_data.async_start_raw_data_collection(_hass(), entry, CONFIG)

    entry.async_create_background_task.assert_not_called()


@pytest.mark.parametrize(
    "stored",
    [{"version": 1, "collected_at": COLLECTED}, {"version": 1}],
)
async def test_start_collects_silently_after_a_discovery(stored):
    """Data older than the last discovery are collected again, without notification."""
    entry = _entry()
    hass = _hass()
    collect = Mock(return_value="coro")
    with (
        patch.object(raw_data, "_store", return_value=_store(stored)),
        _tree("2026-12-03T12:00:00+00:00"),
        patch.object(raw_data, "_async_collect_raw_data", collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)

    collect.assert_called_once_with(hass, entry, CONFIG, False, None)
    entry.async_create_background_task.assert_called_once_with(
        hass, "coro", f"{DOMAIN}_raw_data_entry1"
    )


async def test_start_creates_background_task():
    """Without stored data the collection starts and notifies (first collection)."""
    entry = _entry()
    hass = _hass()
    collect = Mock(return_value="coro")
    with (
        patch.object(raw_data, "_store", return_value=_store(None)) as store_factory,
        patch.object(raw_data, "_async_collect_raw_data", collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)

    store_factory.assert_called_once_with(hass, "entry1")
    collect.assert_called_once_with(hass, entry, CONFIG, True, None)
    entry.async_create_background_task.assert_called_once_with(
        hass, "coro", f"{DOMAIN}_raw_data_entry1"
    )


async def test_start_force_overwrites_stored_data():
    """With force=True the collection starts even if data is stored already."""
    entry = _entry()
    hass = _hass()
    store = _store({"version": 1, "responses": {}})
    collect = Mock(return_value="coro")
    with (
        patch.object(raw_data, "_store", return_value=store),
        patch.object(raw_data, "_async_collect_raw_data", collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG, force=True)

    store.async_load.assert_not_awaited()
    # the button always notifies
    collect.assert_called_once_with(hass, entry, CONFIG, True, None)
    entry.async_create_background_task.assert_called_once_with(
        hass, "coro", f"{DOMAIN}_raw_data_entry1"
    )


KNOWN = {"/user/menu": "<menu/>", "/user/varinfo//120/1": "<varInfo/>"}


def _kept(hass) -> dict:
    return hass.data.get(raw_data._DISCOVERY_RESPONSES_KEY, {})


async def test_keep_discovery_responses():
    """The responses are kept by entry; empty ones replace nothing but remove."""
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    raw_data.async_keep_discovery_responses(hass, "entry2", KNOWN)
    assert _kept(hass) == {"entry1": KNOWN, "entry2": KNOWN}

    raw_data.async_keep_discovery_responses(hass, "entry1", {})
    assert _kept(hass) == {"entry2": KNOWN}


async def test_start_uses_discovery_responses():
    """After a discovery, the collection gets its responses; they are used once."""
    entry = _entry()
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    collect = Mock(return_value="coro")
    with (
        patch.object(raw_data, "_store", return_value=_store(None)),
        patch.object(raw_data, "_async_collect_raw_data", collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)

    collect.assert_called_once_with(hass, entry, CONFIG, True, KNOWN)
    assert _kept(hass) == {}


async def test_start_force_discards_discovery_responses():
    """The button reads everything fresh."""
    entry = _entry()
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    collect = Mock(return_value="coro")
    with (
        patch.object(raw_data, "_store", return_value=_store(None)),
        patch.object(raw_data, "_async_collect_raw_data", collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG, force=True)

    collect.assert_called_once_with(hass, entry, CONFIG, True, None)
    assert _kept(hass) == {}


async def test_skipped_start_discards_discovery_responses():
    """Responses older than the stored data are of no use."""
    entry = _entry()
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    with (
        patch.object(
            raw_data, "_store", return_value=_store({"collected_at": COLLECTED})
        ),
        _tree("2026-11-30T10:00:00+00:00"),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)

    entry.async_create_background_task.assert_not_called()
    assert _kept(hass) == {}


async def test_running_collection_keeps_discovery_responses():
    """A start that finds a collection running leaves the responses alone."""
    entry = _entry()
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    running = Mock()
    running.done.return_value = False
    raw_data._running_tasks(hass)["entry1"] = running

    await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)

    assert _kept(hass) == {"entry1": KNOWN}


async def test_collect_passes_known_responses():
    """Only the missing endpoints are requested."""
    get_all = AsyncMock(return_value=dict(RESPONSES))
    with _patched_collection(_store(), get_all):
        await raw_data._async_collect_raw_data(
            _hass(), _entry(), CONFIG, notify=False, known=KNOWN
        )

    assert get_all.await_args.kwargs["known"] == KNOWN


async def test_start_while_running():
    """A running collection blocks a forced restart and skips a normal start."""
    entry = _entry()
    hass = _hass()
    release = asyncio.Event()
    started: list[asyncio.Task] = []

    async def _collect(*_args):
        await release.wait()

    def _create_task(_hass, coro, _name):
        started.append(asyncio.create_task(coro))
        return started[-1]

    entry.async_create_background_task.side_effect = _create_task
    store = _store(None)
    with (
        patch.object(raw_data, "_store", return_value=store),
        patch.object(raw_data, "_async_collect_raw_data", _collect),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)
        assert len(started) == 1

        with pytest.raises(HomeAssistantError) as err:
            await raw_data.async_start_raw_data_collection(
                hass, entry, CONFIG, force=True
            )
        assert err.value.translation_key == "raw_data_already_running"
        assert err.value.translation_placeholders == {"name": "ETA Boiler"}

        store.async_load.reset_mock()
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG)
        store.async_load.assert_not_awaited()
        assert len(started) == 1

        # Once finished, the task is forgotten and a forced restart works again.
        release.set()
        await started[0]
        assert hass.data[raw_data._TASKS_KEY] == {}
        await raw_data.async_start_raw_data_collection(hass, entry, CONFIG, force=True)
        assert len(started) == 2
        await started[1]


async def test_collect_without_uuid_stores_empty_uuid():
    """A missing instance UUID does not stop the collection; it is stored empty."""
    entry = _entry()
    hass = _hass()
    store = _store(None)
    config = {CONF_HOST: "1.2.3.4", CONF_PORT: 8080}
    with (
        patch.object(raw_data, "_async_collect_raw_data", Mock(return_value="coro")),
        patch.object(raw_data, "_store", return_value=store),
    ):
        await raw_data.async_start_raw_data_collection(hass, entry, config)
    entry.async_create_background_task.assert_called_once()

    with _patched_collection(store, AsyncMock(return_value=dict(RESPONSES))):
        await raw_data._async_collect_raw_data(hass, entry, config)

    saved = store.async_save.await_args.args[0]
    assert saved[INSTANCE_UUID] == ""
    assert saved["responses"] == RESPONSES


@contextmanager
def _patched_collection(store, get_all_raw_responses):
    """Patch everything _async_collect_raw_data talks to.

    Yields the EtaAPI class mock and the persistent notification mock.
    """
    api = Mock()
    api.get_all_raw_responses = get_all_raw_responses
    texts = {
        f"component.{DOMAIN}.exceptions.raw_data_finished.message": "Done: {devicename}"
    }
    with (
        patch.object(raw_data, "_store", return_value=store),
        patch.object(raw_data, "EtaAPI", return_value=api) as eta_api,
        patch.object(raw_data, "async_get_clientsession"),
        patch.object(
            raw_data.translation,
            "async_get_translations",
            AsyncMock(return_value=texts),
        ),
        patch.object(raw_data.persistent_notification, "async_create") as notification,
    ):
        yield eta_api, notification


async def test_collect_stores_responses_and_notifies():
    """The responses plus the instance UUID are stored, then the user is notified."""
    store = _store()
    hass = _hass()
    with (
        patch.object(
            raw_data.dt_util,
            "utcnow",
            return_value=datetime(2026, 11, 24, 10, 0, tzinfo=UTC),
        ),
        _patched_collection(store, AsyncMock(return_value=dict(RESPONSES))) as (
            eta_api,
            notification,
        ),
    ):
        await raw_data._async_collect_raw_data(hass, _entry(), CONFIG)

    semaphore = eta_api.call_args.kwargs["request_semaphore"]
    assert semaphore._value == raw_data.RAW_DATA_MAX_PARALLEL_REQUESTS
    store.async_save.assert_awaited_once_with(
        {
            "version": raw_data.RAW_DATA_VERSION,
            INSTANCE_UUID: UUID,
            "collected_at": "2026-11-24T10:00:00+00:00",
            "responses": RESPONSES,
        }
    )
    notification.assert_called_once_with(
        hass,
        # The texts themselves may change; only check that the translation is
        # used and that the title falls back when it is not translated.
        "Done: ETA",
        title=raw_data._text({}, "raw_data_title"),
        notification_id=f"{DOMAIN}_raw_data_entry1",
    )


async def test_collect_without_notification():
    """A collection after a later discovery stores the data silently."""
    store = _store()
    with _patched_collection(store, AsyncMock(return_value=dict(RESPONSES))) as (
        _,
        notification,
    ):
        await raw_data._async_collect_raw_data(_hass(), _entry(), CONFIG, notify=False)

    store.async_save.assert_awaited_once()
    notification.assert_not_called()


async def test_cancel_collection():
    """A running collection is cancelled and forgotten; nothing else happens."""
    hass = _hass()
    raw_data.async_cancel_raw_data_collection(hass, "entry1")  # none running

    task = asyncio.create_task(asyncio.Event().wait())
    raw_data._running_tasks(hass)["entry1"] = task
    raw_data.async_cancel_raw_data_collection(hass, "entry1")

    with pytest.raises(asyncio.CancelledError):
        await task
    assert hass.data[raw_data._TASKS_KEY] == {}


async def test_collect_failure_stores_nothing():
    """A failed collection is only logged, so it is retried on the next setup."""
    store = _store()
    failing = AsyncMock(side_effect=RuntimeError("menu failed"))
    with _patched_collection(store, failing) as (_, notification):
        await raw_data._async_collect_raw_data(_hass(), _entry(), CONFIG)

    store.async_save.assert_not_awaited()
    notification.assert_not_called()


async def test_collect_cancel_stores_nothing():
    """A cancelled collection stores nothing and passes on the cancellation."""
    store = _store()
    cancelled = AsyncMock(side_effect=asyncio.CancelledError)
    with (
        _patched_collection(store, cancelled) as (_, notification),
        pytest.raises(asyncio.CancelledError),
    ):
        await raw_data._async_collect_raw_data(_hass(), _entry(), CONFIG)

    store.async_save.assert_not_awaited()
    notification.assert_not_called()


def test_broken_translation_falls_back():
    """A translation with unknown placeholders uses the fallback text."""
    texts = {f"component.{DOMAIN}.exceptions.raw_data_finished.message": "{oops}"}
    assert raw_data._text(texts, "raw_data_finished", devicename="X") == (
        raw_data._FALLBACK_TEXTS["raw_data_finished"].format(devicename="X")
    )


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        (
            {"version": 1, "collected_at": "2026-12-05T08:30:00+00:00"},
            "2026-12-05T08:30:00+00:00",
        ),
        ({"version": 1}, None),
        (None, None),
    ],
)
async def test_get_raw_data_collected_at(stored, expected):
    """The time of the stored data, None without data or time."""
    with patch.object(raw_data, "_store", return_value=_store(stored)):
        assert (
            await raw_data.async_get_raw_data_collected_at(_hass(), "entry1")
            == expected
        )


async def test_remove_raw_data_removes_store_file():
    """Deleting an entry removes its stored raw data."""
    store = _store()
    with patch.object(raw_data, "_store", return_value=store) as store_factory:
        await raw_data.async_remove_raw_data(hass := _hass(), "entry1")

    store_factory.assert_called_once_with(hass, "entry1")
    store.async_remove.assert_awaited_once()


async def test_remove_raw_data_drops_discovery_responses():
    """Responses kept for a deleted entry are dropped."""
    hass = _hass()
    raw_data.async_keep_discovery_responses(hass, "entry1", KNOWN)
    with patch.object(raw_data, "_store", return_value=_store()):
        await raw_data.async_remove_raw_data(hass, "entry1")

    assert _kept(hass) == {}


async def test_get_raw_data_fills_missing_uuid():
    """Data collected before the entry had a UUID gets the entry's UUID."""
    entry = _entry()
    entry.data = {INSTANCE_UUID: UUID}
    stored = {"version": 1, INSTANCE_UUID: "", "responses": RESPONSES}
    with patch.object(raw_data, "_store", return_value=_store(stored)):
        data = await raw_data.async_get_raw_data(_hass(), entry)
    assert data[INSTANCE_UUID] == UUID


async def test_get_raw_data_keeps_stored_uuid():
    """A stored UUID is not replaced."""
    entry = _entry()
    entry.data = {INSTANCE_UUID: "other"}
    stored = {"version": 1, INSTANCE_UUID: UUID, "responses": RESPONSES}
    with patch.object(raw_data, "_store", return_value=_store(stored)):
        data = await raw_data.async_get_raw_data(_hass(), entry)
    assert data[INSTANCE_UUID] == UUID
