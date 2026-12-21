"""Tests for the coordinator rounds that read values until their update interval."""

import asyncio
from datetime import timedelta
import logging
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import ClientError, ClientSession
import pytest

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices._api.batch import (
    UNFINISHED,
    gather_until,
    note_request_started,
    read_batch,
)
from custom_components.eta_webservices.api import (
    ENDPOINT_TYPE_FORCED_NUMBER,
    BatchOrder,
    EtaAPI,
    ValueBatch,
    ValueRequest,
)
from custom_components.eta_webservices.const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    FLOAT_DICT,
    LAST_UNREAD_VALUES_WARNING_TIMESTAMP,
    MAX_MISSED_UPDATES,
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
    ValueRounds,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT

_MODULE = "custom_components.eta_webservices.coordinator"

A = "/120/1/0/0/1"
B = "/120/1/0/0/2"
C = "/120/1/0/0/3"
SWITCH = "/120/1/0/0/4"
WRITABLE = "/120/1/0/0/5"


@pytest.fixture(autouse=True)
def _no_session():
    with (
        patch(f"{_MODULE}.async_get_clientsession", return_value=MagicMock()),
        patch("homeassistant.helpers.frame.report_usage"),
    ):
        yield


def _config(interval: int = 60) -> dict:
    return {
        CONF_HOST: "eta",
        CONF_PORT: 8080,
        UPDATE_INTERVAL: interval,
        FLOAT_DICT: {
            "a": {"url": A, "unit": "°C"},
            "b": {"url": B, "unit": "°C"},
            "c": {"url": C, "unit": "°C"},
        },
        TEXT_DICT: {},
        SWITCHES_DICT: {
            "s": {"url": SWITCH, "valid_values": {"on_value": 1803, "off_value": 1802}}
        },
        WRITABLE_DICT: {"w_writable": {"url": WRITABLE, "unit": "°C"}},
        PENDING_DICT: {},
        CHOSEN_FLOAT_SENSORS: ["a", "b", "c"],
        CHOSEN_TEXT_SENSORS: [],
        CHOSEN_SWITCHES: ["s"],
        CHOSEN_WRITABLE_SENSORS: ["w_writable"],
        CHOSEN_PENDING_SENSORS: [],
    }


class SlowTerminal:
    """Answers reads at once, except for the uris in slow, which never answer.

    Like the terminal, it answers at most slots requests at a time.
    """

    def __init__(self, values: dict, slots: int = 10) -> None:  # noqa: D107
        self.values = values
        self.slow: set[str] = set()
        self.sent: list[str] = []
        self.cancelled: list[str] = []
        self.slots = asyncio.Semaphore(slots)

    async def read_value(self, request: ValueRequest):
        """Answer one read like EtaAPI.read_value."""
        async with self.slots:
            note_request_started()
            self.sent.append(request.uri)
            if request.uri in self.slow:
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    self.cancelled.append(request.uri)
                    raise
        value = self.values[request.uri]
        if isinstance(value, BaseException):
            raise value
        return value


def _api(terminal: SlowTerminal) -> EtaAPI:
    """Return a real EtaAPI whose single reads are answered by the terminal."""
    api = EtaAPI(MagicMock(spec=ClientSession), "eta", 8080, max_concurrent_requests=1)
    api.read_value = terminal.read_value  # type: ignore[method-assign]
    return api


def _sensor_coordinator(terminal: SlowTerminal, interval: float = 0.2):
    coordinator = ETASensorUpdateCoordinator(MagicMock(), _config())
    coordinator.update_interval = timedelta(seconds=interval)
    coordinator._create_eta_client = MagicMock(side_effect=lambda: _api(terminal))
    return coordinator


async def _round(coordinator):
    coordinator.data = await coordinator._async_update_data()
    return coordinator.data


# -- batch reads ---------------------------------------------------------------


def test_batch_order_sort():
    """Waiting requests go first, slow or failed ones last."""
    order = BatchOrder()
    order.first = {"c", "d"}
    order.last = {"a", "d"}
    assert order.sort(["a", "b", "c", "d"]) == ["c", "b", "d", "a"]


async def test_gather_until_cancels_what_is_not_done():
    """Results by the deadline are kept, the rest is cancelled."""
    loop = asyncio.get_running_loop()
    cancelled = []

    async def never():
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    async def fails():
        raise ClientError("boom")

    async def value():
        return 1

    results = await gather_until([value, never, fails], loop.time() + 0.05)
    assert results[0] == 1
    assert results[1] is UNFINISHED
    assert isinstance(results[2], ClientError)
    assert cancelled == [True]


async def test_gather_until_without_deadline_waits_for_all():
    """Without a deadline every awaitable finishes."""

    async def late():
        await asyncio.sleep(0.01)
        return "late"

    assert await gather_until([late, late], None) == ["late", "late"]


async def test_gather_until_cancelled_from_outside_cancels_its_tasks():
    """Cancelling the batch cancels every request of it."""
    cancelled = []

    async def never():
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    task = asyncio.ensure_future(gather_until([never, never], None))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cancelled == [True, True]


async def test_read_batch_puts_waiting_requests_first_and_slow_ones_last():
    """A slow request goes last next time, the ones it held up first."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0}, slots=1)
    terminal.slow = {A}
    requests = {uri: ValueRequest(uri) for uri in (A, B, C)}
    order = BatchOrder()
    loop = asyncio.get_running_loop()

    batch = await read_batch(requests, terminal.read_value, loop.time() + 0.05, order)

    assert batch.values == {}
    assert (batch.hung, batch.waiting) == ([A], [B, C])
    assert (batch.requested, batch.unfinished) == (3, 3)
    assert (order.first, order.last) == ({B, C}, {A})

    terminal.sent.clear()
    batch = await read_batch(requests, terminal.read_value, loop.time() + 0.05, order)
    assert terminal.sent == [B, C, A]
    assert batch.values == {B: 2.0, C: 3.0}
    assert (order.first, order.last) == (set(), {A})

    # read again: back to its place
    terminal.slow = set()
    terminal.sent.clear()
    await read_batch(requests, terminal.read_value, loop.time() + 0.05, order)
    assert terminal.sent == [B, C, A]
    assert order.last == set()
    terminal.sent.clear()
    await read_batch(requests, terminal.read_value, loop.time() + 0.05, order)
    assert terminal.sent == [A, B, C]


async def test_read_batch_puts_failed_requests_last():
    """A failed request goes last until it is read."""
    terminal = SlowTerminal({A: ClientError("boom"), B: 2.0})
    requests = {uri: ValueRequest(uri) for uri in (A, B)}
    order = BatchOrder()

    batch = await read_batch(requests, terminal.read_value, None, order)

    assert isinstance(batch.failed[A], ClientError)
    assert order.last == {A}
    assert order.sort([A, B]) == [B, A]


async def test_read_values_reads_values_and_switch_states():
    """A switch request reads the raw state, any other request the value."""
    api = EtaAPI(MagicMock(spec=ClientSession), "eta", 8080)
    api._http.get_data = AsyncMock(return_value=(21.5, "°C"))  # type: ignore[method-assign]
    api.get_switch_state = AsyncMock(return_value=1803)  # type: ignore[method-assign]

    batch = await api.read_values(
        {
            "value": ValueRequest(A, force_string_handling=True),
            "switch": ValueRequest(SWITCH, switch=True),
        }
    )

    assert batch.values == {"value": 21.5, "switch": 1803}
    api._http.get_data.assert_awaited_once_with(
        A, force_number_handling=False, force_string_handling=True
    )
    api.get_switch_state.assert_awaited_once_with(SWITCH)


async def test_read_values_leaves_out_failed_values():
    """A failed value is reported as failed, not as a value."""
    api = EtaAPI(MagicMock(spec=ClientSession), "eta", 8080)
    api._http.get_data = AsyncMock(side_effect=ClientError("boom"))  # type: ignore[method-assign]

    batch = await api.read_values({A: ValueRequest(A)})

    assert batch.values == {}
    assert isinstance(batch.failed[A], ClientError)
    assert batch.unfinished == 0


# -- keeping the last value ----------------------------------------------------


def test_value_rounds_keep_the_last_value_until_the_limit():
    """A value not read keeps its last value for MAX_MISSED_UPDATES - 1 rounds."""
    rounds = ValueRounds()
    data = rounds.keep_last(None, {A: 1.0, B: 2.0}, [A, B])
    assert data == {A: 1.0, B: 2.0}

    for _ in range(MAX_MISSED_UPDATES - 1):
        data = rounds.keep_last(data, {A: 1.5}, [A, B])
        assert data == {A: 1.5, B: 2.0}

    data = rounds.keep_last(data, {A: 1.5}, [A, B])
    assert data == {A: 1.5}

    # back as soon as it is read again
    data = rounds.keep_last(data, {A: 1.5, B: 2.5}, [A, B])
    assert data == {A: 1.5, B: 2.5}
    assert rounds.missed == {}


def test_value_rounds_never_read_value_stays_missing():
    """A value without any last value is not made up."""
    rounds = ValueRounds()
    assert rounds.keep_last(None, {}, [A]) == {}
    assert rounds.missed == {A: 1}


def test_value_rounds_note_read_resets_the_count():
    """A value read by the fast poll counts as read."""
    rounds = ValueRounds()
    data = rounds.keep_last(None, {A: 1.0}, [A])
    for _ in range(MAX_MISSED_UPDATES - 1):
        data = rounds.keep_last(data, {}, [A])
    rounds.note_read([A])
    assert rounds.keep_last(data, {}, [A]) == {A: 1.0}


# -- sensor coordinator --------------------------------------------------------


async def test_sensor_round_uses_what_was_read_by_the_deadline():
    """Values read in time are used; the others keep their last value."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0, SWITCH: 1803})
    coordinator = _sensor_coordinator(terminal)

    assert await _round(coordinator) == {A: 1.0, B: 2.0, C: 3.0, SWITCH: True}

    terminal.values.update({A: 1.1, B: 2.1, C: 3.1, SWITCH: 1802})
    terminal.slow = {B, C}
    data = await _round(coordinator)

    assert data == {A: 1.1, B: 2.0, C: 3.0, SWITCH: False}
    assert sorted(terminal.cancelled) == [B, C]


async def test_sensor_round_drops_a_value_after_the_missed_updates():
    """After MAX_MISSED_UPDATES rounds without a value, it is left out."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0, SWITCH: 1803})
    coordinator = _sensor_coordinator(terminal, interval=0.05)
    await _round(coordinator)

    terminal.slow = {C}
    for _ in range(MAX_MISSED_UPDATES - 1):
        assert C in await _round(coordinator)
    assert C not in await _round(coordinator)

    terminal.slow = set()
    assert (await _round(coordinator))[C] == 3.0


async def test_sensor_round_does_not_always_cut_off_the_same_values():
    """Values held up by a slow one go first next time, the slow one last."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0, SWITCH: 1803}, slots=1)
    coordinator = _sensor_coordinator(terminal, interval=0.05)
    await _round(coordinator)

    terminal.slow = {B}
    terminal.values.update({A: 1.1, C: 3.1, SWITCH: 1802})
    assert await _round(coordinator) == {A: 1.1, B: 2.0, C: 3.0, SWITCH: True}

    terminal.sent.clear()
    # sensors and switches share one batch
    assert await _round(coordinator) == {A: 1.1, B: 2.0, C: 3.1, SWITCH: False}
    assert terminal.sent == [C, SWITCH, A, B]


async def test_sensor_round_warns_about_unread_values(caplog):
    """A round with unread values succeeds, with a rate-limited warning."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0, SWITCH: 1803})
    coordinator = _sensor_coordinator(terminal, interval=0.05)
    terminal.slow = {C}

    with caplog.at_level(logging.WARNING, logger=_MODULE):
        await _round(coordinator)
        await _round(coordinator)

    warnings = [r for r in caplog.records if r.name == _MODULE]
    assert len(warnings) == 1
    assert "1 of 4 values could not be read within" in warnings[0].getMessage()
    assert LAST_UNREAD_VALUES_WARNING_TIMESTAMP in coordinator.config


async def test_sensor_round_deadline_is_the_update_interval():
    """The batch is read until one update interval from now."""
    coordinator = ETASensorUpdateCoordinator(MagicMock(), _config(interval=45))
    client = MagicMock()
    client.read_values = AsyncMock(return_value=ValueBatch())
    coordinator._create_eta_client = MagicMock(return_value=client)
    loop = asyncio.get_running_loop()

    before = loop.time()
    await coordinator._async_update_data()

    deadline = client.read_values.call_args.args[1]
    assert before + 45 <= deadline <= loop.time() + 45


async def test_sensor_round_keeps_values_while_paused():
    """While the coordinators are paused the entities keep their values."""
    coordinator = ETASensorUpdateCoordinator(MagicMock(), _config())
    coordinator.data = {A: 1.0}
    coordinator.config[PAUSE_COORDINATORS_START_TIMESTAMP] = 1000.0
    with patch(f"{_MODULE}.time") as mock_time:
        mock_time.time.return_value = 1010.0
        assert await coordinator._async_update_data() == {A: 1.0}


# -- writable, pending, error and fast coordinators ----------------------------


async def test_writable_round_keeps_the_last_value():
    """The writable coordinator reads until its interval and keeps last values."""
    terminal = SlowTerminal({WRITABLE: 21.0})
    coordinator = ETAWritableUpdateCoordinator(MagicMock(), _config())
    coordinator.update_interval = timedelta(seconds=0.05)
    coordinator._create_eta_client = MagicMock(side_effect=lambda: _api(terminal))

    assert await _round(coordinator) == {WRITABLE: 21.0}
    terminal.slow = {WRITABLE}
    assert await _round(coordinator) == {WRITABLE: 21.0}
    assert terminal.cancelled == [WRITABLE]


def _pending_coordinator(terminal: SlowTerminal):
    config = _config()
    config[PENDING_DICT] = {
        "p1": {"url": A, "unit": ""},
        "p2": {"url": B, "unit": ""},
    }
    entry = MagicMock(spec=ConfigEntry)
    entry.data = {
        FLOAT_DICT: {},
        CHOSEN_FLOAT_SENSORS: [],
        PENDING_DICT: dict(config[PENDING_DICT]),
        CHOSEN_PENDING_SENSORS: [],
    }
    entry.options = {}
    entry.pref_disable_polling = False
    hass = MagicMock()
    coordinator = ETAPendingNodeCoordinator(hass, config, entry)
    coordinator.update_interval = timedelta(seconds=0.05)
    api = _api(terminal)
    coordinator._create_eta_client = MagicMock(return_value=api)
    return coordinator, api, hass


async def test_pending_round_checks_unread_nodes_next_time():
    """Nodes not read by the deadline stay pending, without an error."""
    terminal = SlowTerminal({A: 1.0, B: 2.0})
    terminal.slow = {A, B}
    coordinator, api, hass = _pending_coordinator(terminal)
    api.get_data = AsyncMock(return_value=(1.0, "%"))  # type: ignore[method-assign]

    assert await coordinator._async_update_data() is False
    assert set(coordinator.pending_dict) == {"p1", "p2"}
    hass.config_entries.async_update_entry.assert_not_called()


async def test_pending_promotion_stops_at_the_deadline():
    """Nodes whose details are not read in time are promoted next time."""
    terminal = SlowTerminal({A: 1.0, B: 2.0})
    coordinator, api, hass = _pending_coordinator(terminal)

    async def get_data(uri):
        if uri == B:
            await asyncio.Event().wait()
        return 1.0, "%"

    api.get_data = AsyncMock(side_effect=get_data)  # type: ignore[method-assign]

    assert await coordinator._async_update_data() is True
    assert set(coordinator.pending_dict) == {"p2"}
    options = hass.config_entries.async_update_entry.call_args.kwargs["options"]
    assert set(options[FLOAT_DICT]) == {"p1"}


async def test_pending_promotion_skips_a_node_that_fails():
    """A node whose details cannot be read is skipped, the others promoted."""
    terminal = SlowTerminal({A: 1.0, B: 2.0})
    coordinator, api, _hass = _pending_coordinator(terminal)

    async def get_data(uri):
        if uri == A:
            raise ClientError("boom")
        return 2.0, "%"

    api.get_data = AsyncMock(side_effect=get_data)  # type: ignore[method-assign]

    assert await coordinator._async_update_data() is True
    assert set(coordinator.pending_dict) == {"p1"}


async def test_error_round_times_out_after_its_interval():
    """The error coordinator gives up after its update interval."""
    coordinator = ETAErrorUpdateCoordinator(MagicMock(), _config())
    coordinator.update_interval = timedelta(seconds=0.05)

    async def never():
        await asyncio.Event().wait()

    client = MagicMock()
    client.get_errors = AsyncMock(side_effect=never)
    coordinator._create_eta_client = MagicMock(return_value=client)

    with pytest.raises(Exception, match="not reachable"):
        await coordinator._async_update_data()


async def test_fast_round_merges_what_was_read_and_counts_it_as_read():
    """The fast poll updates the values read in time and resets their misses."""
    terminal = SlowTerminal({A: 1.0, B: 2.0, C: 3.0, SWITCH: 1803, WRITABLE: 21.0})
    sensor = _sensor_coordinator(terminal, interval=0.05)
    writable = ETAWritableUpdateCoordinator(MagicMock(), sensor.config)
    writable.update_interval = timedelta(seconds=0.05)
    writable._create_eta_client = MagicMock(side_effect=lambda: _api(terminal))
    await _round(sensor)
    await _round(writable)
    sensor.last_update_success = True
    sensor.async_update_listeners = MagicMock()
    writable.async_update_listeners = MagicMock()
    sensor.rounds.missed[A] = MAX_MISSED_UPDATES - 1

    fast = ETAFastUpdateCoordinator(
        MagicMock(), sensor.config, MagicMock(), sensor, writable
    )
    fast.update_interval = timedelta(seconds=0.05)
    fast._create_eta_client = MagicMock(side_effect=lambda: _api(terminal))
    terminal.values.update({A: 1.5, B: 2.5, WRITABLE: 22.0})
    terminal.slow = {B}

    with patch(f"{_MODULE}.async_fast_uris", return_value=({A, B, WRITABLE}, 0)):
        assert await fast._async_update_data() == 2

    assert sensor.data[A] == 1.5
    assert sensor.data[B] == 2.0  # not read in time: unchanged
    assert writable.data[WRITABLE] == 22.0
    assert A not in sensor.rounds.missed


async def test_regular_and_fast_poll_read_numeric_loadtime():
    """Both polls use the raw value and scale factor for a unitless loadtime."""
    config = {
        **_config(),
        FLOAT_DICT: {
            "a": {"url": A, "unit": "s", "endpoint_type": ENDPOINT_TYPE_FORCED_NUMBER}
        },
        CHOSEN_FLOAT_SENSORS: ["a"],
        CHOSEN_SWITCHES: [],
        CHOSEN_WRITABLE_SENSORS: [],
    }
    sensor = ETASensorUpdateCoordinator(MagicMock(), config)
    writable = ETAWritableUpdateCoordinator(MagicMock(), config)
    fast = ETAFastUpdateCoordinator(MagicMock(), config, MagicMock(), sensor, writable)
    value_xml = (
        '<eta><value unit="" strValue="1h 0m" scaleFactor="10" '
        'decPlaces="0">{}</value></eta>'
    )

    with (
        patch.object(
            APIClient,
            "get_text",
            side_effect=[value_xml.format(36001), value_xml.format(36002)],
        ),
        patch(f"{_MODULE}.async_fast_uris", return_value=({A}, 0)),
    ):
        assert await _round(sensor) == {A: 3600.1}
        sensor.last_update_success = True
        sensor.async_update_listeners = MagicMock()

        assert await fast._async_update_data() == 1

    assert sensor.data == {A: 3600.2}
    sensor.async_update_listeners.assert_called_once()
