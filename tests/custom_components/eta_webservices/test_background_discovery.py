"""Tests for the endpoint discovery running in the background after setup."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices._api.sensor_discovery_v11 import (
    SensorDiscoveryV11,
)
from custom_components.eta_webservices._api.sensor_discovery_v12 import (
    SensorDiscoveryV12,
)
from custom_components.eta_webservices.config_flow import (
    EtaFlowHandler,
    EtaOptionsFlowHandler,
)
from custom_components.eta_webservices.const import (
    BACKGROUND_DISCOVERY,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    ENABLE_DEBUG_LOGGING,
    FLOAT_DICT,
    FORCE_LEGACY_MODE,
    MAX_PARALLEL_REQUESTS,
    PAUSE_COORDINATORS_START_TIMESTAMP,
    PENDING_DICT,
    PRESET,
    PRESET_ALL,
    PRESET_NONE,
    PRESET_RECOMMENDED,
    READ_ONLY,
    REQUEST_SEMAPHORE,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.discovery import (
    async_run_background_discovery,
    discovery_notification_id,
    notification_text,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant

API_VERSION_CHECK = (
    "custom_components.eta_webservices.config_flow.EtaAPI.is_correct_api_version"
)
GET_ALL_SENSORS = "custom_components.eta_webservices.discovery.EtaAPI.get_all_sensors"
SAVE_TREE = "custom_components.eta_webservices.discovery.async_save_menu_tree"
REMOVE_TREE = "custom_components.eta_webservices.discovery.async_remove_menu_tree"
MENU_TREE = [
    {
        "uri": "/0",
        "name": "Kessel",
        "children": [
            {"uri": "/1", "name": "A"},
            {"uri": "/2", "name": "B"},
            {"uri": "/3", "name": "C"},
            {"uri": "/4", "name": "D"},
        ],
    }
]
KEEP_RESPONSES = (
    "custom_components.eta_webservices.discovery.async_keep_discovery_responses"
)
PROGRESS_INTERVAL = "custom_components.eta_webservices.utils.progress.PROGRESS_INTERVAL"
NOTIFICATION = "custom_components.eta_webservices.discovery.persistent_notification"


def _endpoint(url: str, unit: str = "°C") -> dict:
    return {
        "url": url,
        "unit": unit,
        "value": 1.0,
        "endpoint_type": "DEFAULT",
        "friendly_name": "Test",
        "valid_values": None,
    }


def _add_entry(hass: HomeAssistant, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=9,
        title="Boiler",
        data={
            CONF_NAME: "Boiler",
            CONF_HOST: "192.168.0.25",
            CONF_PORT: 8080,
            STABLE_ID: "boiler",
            FORCE_LEGACY_MODE: False,
            MAX_PARALLEL_REQUESTS: 5,
            UPDATE_INTERVAL: 60,
            BACKGROUND_DISCOVERY: True,
        },
        options=options or {},
    )
    entry.add_to_hass(hass)
    return entry


def _runtime_config(entry: MockConfigEntry) -> dict:
    return {**entry.data, REQUEST_SEMAPHORE: asyncio.Semaphore(5)}


RAW_RESPONSES = {"/user/menu": "<menu/>", "/user/var//40/1": "<value/>"}


async def _fill_dicts(
    force_legacy_mode,
    float_dict,
    switches_dict,
    text_dict,
    writable_dict,
    pending_dict,
    progress_callback=None,
    stable_id=None,
    menu_tree=None,
    raw_responses=None,
    unread_endpoints=None,
):
    assert stable_id == "boiler"
    progress_callback("halfway", 0.5)
    if menu_tree is not None:
        menu_tree.extend(MENU_TREE)
    if raw_responses is not None:
        raw_responses.update(RAW_RESPONSES)
    float_dict["eta_boiler_1"] = _endpoint("/1")
    switches_dict["eta_boiler_2"] = _endpoint("/2", "")
    text_dict["eta_boiler_3"] = _endpoint("/3", "")
    writable_dict["eta_boiler_1_writable"] = _endpoint("/1")
    pending_dict["eta_boiler_4"] = _endpoint("/4", "")
    return True


# ---------------------------------------------------------------------------
# async_run_background_discovery
# ---------------------------------------------------------------------------


async def test_discovery_stores_menu_tree_before_entry_update(hass: HomeAssistant):
    """Tree, discovery time and raw responses are kept before the reloading update."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)
    calls: list[str] = []

    def _keep(hass_, entry_id, responses):
        calls.append("keep")
        assert entry_id == entry.entry_id
        assert responses == RAW_RESPONSES

    async def _save(hass_, entry_id, tree, last_discovery):
        calls.append("save")
        assert entry_id == entry.entry_id
        assert tree == MENU_TREE
        assert last_discovery is not None

    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_dicts),
        patch(NOTIFICATION),
        patch(SAVE_TREE, side_effect=_save),
        patch(REMOVE_TREE) as remove_tree,
        patch(KEEP_RESPONSES, side_effect=_keep),
        patch.object(
            hass.config_entries,
            "async_update_entry",
            side_effect=lambda *a, **k: calls.append("update"),
        ),
    ):
        await async_run_background_discovery(hass, entry, config)

    assert calls == ["save", "keep", "update"]
    remove_tree.assert_not_called()


async def test_discovery_without_tree_removes_old_tree(hass: HomeAssistant):
    """An empty tree never leaves an old tree next to the new data."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)

    async def _no_tree(*args, menu_tree=None, **kwargs):
        return await _fill_dicts(*args, **kwargs)

    with (
        patch(GET_ALL_SENSORS, side_effect=_no_tree),
        patch(NOTIFICATION),
        patch(SAVE_TREE) as save_tree,
        patch(REMOVE_TREE) as remove_tree,
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)

    save_tree.assert_not_called()
    remove_tree.assert_awaited_once_with(hass, entry.entry_id)
    update_entry.assert_called_once()


async def test_discovery_survives_failed_tree_save(hass: HomeAssistant):
    """A failing tree store must not lose the discovered endpoints."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)

    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_dicts),
        patch(NOTIFICATION),
        patch(SAVE_TREE, side_effect=OSError("disk full")),
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)

    update_entry.assert_called_once()


async def test_discovery_stores_results_and_selects_everything(hass: HomeAssistant):
    """Results land in entry.data, everything is chosen and the flag is cleared."""
    entry = _add_entry(
        hass,
        # Stale selection copies must not shadow the new data; other options stay.
        options={FLOAT_DICT: {}, CHOSEN_FLOAT_SENSORS: [], UPDATE_INTERVAL: 30},
    )
    config = _runtime_config(entry)

    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_dicts),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
        # every progress step at once (the interval itself: test_progress.py)
        patch(PROGRESS_INTERVAL, 0),
    ):
        await async_run_background_discovery(hass, entry, config)

    update_entry.assert_called_once()
    data = update_entry.call_args.kwargs["data"]
    options = update_entry.call_args.kwargs["options"]
    assert BACKGROUND_DISCOVERY not in data
    assert set(data[FLOAT_DICT]) == {"eta_boiler_1"}
    assert data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_1"]
    assert data[CHOSEN_SWITCHES] == ["eta_boiler_2"]
    assert data[CHOSEN_TEXT_SENSORS] == ["eta_boiler_3"]
    assert data[CHOSEN_WRITABLE_SENSORS] == ["eta_boiler_1_writable"]
    assert data[CHOSEN_PENDING_SENSORS] == ["eta_boiler_4"]
    assert data[STABLE_ID] == "boiler"
    assert options == {UPDATE_INTERVAL: 30}
    assert config[PAUSE_COORDINATORS_START_TIMESTAMP] is None

    messages = [c.args[1] for c in notification.async_create.call_args_list]
    assert "Boiler: 0 %" in messages[0]
    assert any("Boiler: 50 %" in m for m in messages)
    assert "5 entities were added" in messages[-1]
    assert "compatibility mode" not in messages[-1]
    assert all(
        c.kwargs["notification_id"] == discovery_notification_id(entry.entry_id)
        for c in notification.async_create.call_args_list
    )


async def test_discovery_triggers_reload_via_update_listener(hass: HomeAssistant):
    """Storing the results fires the entry's update listener (which reloads)."""
    entry = _add_entry(hass)
    listener = AsyncMock()
    entry.add_update_listener(listener)

    with patch(GET_ALL_SENSORS, side_effect=_fill_dicts), patch(NOTIFICATION):
        await async_run_background_discovery(hass, entry, _runtime_config(entry))
        await hass.async_block_till_done()

    listener.assert_awaited_once()
    assert BACKGROUND_DISCOVERY not in entry.data
    assert entry.data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_1"]


async def test_discovery_mentions_legacy_mode(hass: HomeAssistant):
    """The finished notification mentions the compatibility mode if it was used."""
    entry = _add_entry(hass)

    async def _legacy(*args, **kwargs):
        await _fill_dicts(*args, **kwargs)
        return False

    with (
        patch(GET_ALL_SENSORS, side_effect=_legacy),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry"),
    ):
        await async_run_background_discovery(hass, entry, _runtime_config(entry))

    assert "compatibility mode" in notification.async_create.call_args.args[1]


async def test_discovery_mentions_varinfo_fallback(hass: HomeAssistant):
    """A v1.2 terminal without readable varinfo gets its own compatibility text."""
    entry = _add_entry(hass)

    async def _varinfo_fallback(self, *args, **kwargs):
        await _fill_dicts(*args, **kwargs)
        self.varinfo_fallback = True
        return False

    with (
        patch(GET_ALL_SENSORS, new=_varinfo_fallback),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry"),
    ):
        await async_run_background_discovery(hass, entry, _runtime_config(entry))

    message = notification.async_create.call_args.args[1]
    assert "reports API v1.2, but its metadata (varinfo) could not be read" in message
    assert "does not support API v1.2" not in message


async def test_discovery_warns_about_unread_endpoints(hass: HomeAssistant):
    """The finished notification warns if endpoints could not be read."""
    entry = _add_entry(hass)

    async def _unread(*args, unread_endpoints=None, **kwargs):
        result = await _fill_dicts(*args, **kwargs)
        unread_endpoints.update({"/5": TimeoutError(), "/6": TimeoutError()})
        return result

    with (
        patch(GET_ALL_SENSORS, side_effect=_unread),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry"),
    ):
        await async_run_background_discovery(hass, entry, _runtime_config(entry))

    message = notification.async_create.call_args.args[1]
    assert "2 values could not be read" in message
    assert "Rediscover" in message


async def test_discovery_without_unread_endpoints_has_no_warning(
    hass: HomeAssistant,
):
    """Without unread endpoints the notification has no warning."""
    entry = _add_entry(hass)

    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_dicts),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry"),
    ):
        await async_run_background_discovery(hass, entry, _runtime_config(entry))

    assert "could not be read" not in notification.async_create.call_args.args[1]


async def test_discovery_failure_keeps_flag(hass: HomeAssistant):
    """A failed discovery stores nothing and shows a failure notification."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)

    with (
        patch(GET_ALL_SENSORS, side_effect=RuntimeError("boom")),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)

    update_entry.assert_not_called()
    assert entry.data[BACKGROUND_DISCOVERY] is True
    assert "failed" in notification.async_create.call_args.args[1]
    assert config[PAUSE_COORDINATORS_START_TIMESTAMP] is None


async def test_discovery_fails_if_api_version_check_fails(hass: HomeAssistant):
    """A failed version check fails the discovery instead of using the legacy mode."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)

    with (
        patch(
            "custom_components.eta_webservices.discovery.EtaAPI.is_correct_api_version",
            AsyncMock(side_effect=TimeoutError()),
        ),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)

    update_entry.assert_not_called()
    assert entry.data[BACKGROUND_DISCOVERY] is True
    assert "failed" in notification.async_create.call_args.args[1]


async def test_discovery_cancel_keeps_flag_and_dismisses(hass: HomeAssistant):
    """Cancelling (unload/shutdown) re-raises, keeps the flag and cleans up."""
    entry = _add_entry(hass)
    config = _runtime_config(entry)
    started = asyncio.Event()

    async def _hang(*args, **kwargs):
        started.set()
        await asyncio.Event().wait()

    with (
        patch(GET_ALL_SENSORS, side_effect=_hang),
        patch(NOTIFICATION) as notification,
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        task = asyncio.create_task(async_run_background_discovery(hass, entry, config))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    update_entry.assert_not_called()
    notification.async_dismiss.assert_called_once_with(
        hass, discovery_notification_id(entry.entry_id)
    )
    assert entry.data[BACKGROUND_DISCOVERY] is True
    assert config[PAUSE_COORDINATORS_START_TIMESTAMP] is None


def test_text_uses_translation_and_falls_back():
    """Translated texts are used; missing or broken ones fall back to English."""
    key = f"component.{DOMAIN}.exceptions.discovery_finished.message"
    assert (
        notification_text(
            {key: "{name}: {count} neu"}, "discovery_finished", name="A", count=3
        )
        == "A: 3 neu"
    )
    assert "3 entities" in notification_text(
        {}, "discovery_finished", name="A", count=3
    )
    assert "3 entities" in notification_text(
        {key: "{unknown}"}, "discovery_finished", name="A", count=3
    )


# ---------------------------------------------------------------------------
# Clean cancellation of the discovery classes
# ---------------------------------------------------------------------------


class _HangingCounter:
    """Coroutine factory that never finishes and counts starts/cancellations."""

    def __init__(self) -> None:
        self.started = 0
        self.cancelled = 0

    async def __call__(self, *args, **kwargs):
        self.started += 1
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled += 1
            raise


def _http_mock(num_uris: int) -> MagicMock:
    http = MagicMock()
    http.get_sensors_dict = AsyncMock(
        return_value={f"_fub_node{i}": [f"/1/{i}"] for i in range(num_uris)}
    )
    http.host = "192.168.0.25"
    return http


async def _cancel_while_running(discovery, counter: _HangingCounter, expected: int):
    task = asyncio.create_task(discovery.get_all_sensors({}, {}, {}, {}, {}))
    for _ in range(20):
        await asyncio.sleep(0)
        if counter.started == expected:
            break
    assert counter.started == expected
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    # Every child request was cancelled together with the discovery.
    assert counter.cancelled == expected


async def test_v12_discovery_cancels_child_tasks():
    """Cancelling the v1.2 discovery cancels all pending varinfo requests."""
    http = _http_mock(10)
    discovery = SensorDiscoveryV12(http)
    counter = _HangingCounter()
    with patch.object(discovery, "_fetch_varinfo_raw", new=counter):
        await _cancel_while_running(discovery, counter, 10)


async def test_v12_discovery_cancels_data_tasks():
    """Cancelling during the value phase cancels all pending var requests."""
    http = _http_mock(10)
    counter = _HangingCounter()
    http.get_data_plus_raw = counter
    discovery = SensorDiscoveryV12(http)
    with patch.object(discovery, "_fetch_varinfo_raw", AsyncMock(return_value={})):
        await _cancel_while_running(discovery, counter, 10)


async def test_v11_discovery_cancels_child_tasks():
    """Cancelling the v1.1 discovery cancels all pending var requests."""
    http = _http_mock(10)
    counter = _HangingCounter()
    http.get_data_plus_raw = counter
    await _cancel_while_running(SensorDiscoveryV11(http), counter, 10)


# ---------------------------------------------------------------------------
# Config flow / options flow
# ---------------------------------------------------------------------------


def _make_config_flow() -> EtaFlowHandler:
    flow = EtaFlowHandler()
    flow.hass = MagicMock()
    flow.async_update_progress = Mock()
    flow.data = {
        CONF_NAME: "Boiler",
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 8080,
        FORCE_LEGACY_MODE: False,
        ENABLE_DEBUG_LOGGING: False,
        STABLE_ID: "boiler",
    }
    return flow


async def test_user_form_has_no_background_option():
    """Background discovery and legacy mode are no longer offered in the first form."""
    flow = _make_config_flow()
    flow.async_show_form = Mock(return_value="form")

    await flow._show_config_form_user({CONF_HOST: "0.0.0.0", CONF_PORT: "8080"})

    schema = flow.async_show_form.call_args.kwargs["data_schema"].schema
    keys = {str(key) for key in schema}
    assert BACKGROUND_DISCOVERY not in keys
    assert FORCE_LEGACY_MODE not in keys
    assert {CONF_NAME, CONF_HOST, CONF_PORT} <= keys


async def test_connection_check_discovers_nothing():
    """The flow only checks the connection; discovery runs after the setup."""
    flow = _make_config_flow()
    with (
        patch.object(flow, "_test_url", AsyncMock(return_value=1)),
        patch(GET_ALL_SENSORS) as get_all_sensors,
        patch("asyncio.sleep", AsyncMock()),
    ):
        await flow._async_check_connection("192.168.0.25", 8080)

    get_all_sensors.assert_not_called()
    assert flow._endpoint_discovery_error is None


@pytest.mark.parametrize(
    ("result", "error"),
    [(0, "no_eta_endpoint"), (-1, "unknown_host"), (TimeoutError(), "unknown_host")],
)
async def test_connection_check_errors(result, error):
    """A wrong answer or no answer sets the error shown on the first form."""
    flow = _make_config_flow()
    test_url = (
        AsyncMock(side_effect=result)
        if isinstance(result, Exception)
        else AsyncMock(return_value=result)
    )
    with (
        patch.object(flow, "_test_url", test_url),
        patch("asyncio.sleep", AsyncMock()),
    ):
        await flow._async_check_connection("192.168.0.25", 8080)

    assert flow._endpoint_discovery_error == error


@pytest.mark.parametrize(("correct_version", "legacy"), [(True, False), (False, True)])
async def test_test_url_checks_api_version(correct_version, legacy):
    """A terminal answers with its API version; before v1.2 is legacy mode."""
    flow = _make_config_flow()
    with (
        patch(API_VERSION_CHECK, AsyncMock(return_value=correct_version)) as check,
        patch("custom_components.eta_webservices.config_flow.async_get_clientsession"),
    ):
        assert await flow._test_url("192.168.0.25", 8080) == 1

    check.assert_awaited_once()
    assert flow._legacy_api_version is legacy


@pytest.mark.parametrize(
    ("error", "result"),
    [
        (aiohttp.ClientConnectionError(), -1),
        (OSError(), -1),
        (KeyError("eta"), 0),
        (ValueError("not xml"), 0),
    ],
)
async def test_test_url_errors(error, result):
    """No connection is -1 (unknown host), an answer without ETA API is 0."""
    flow = _make_config_flow()
    with (
        patch(API_VERSION_CHECK, AsyncMock(side_effect=error)),
        patch("custom_components.eta_webservices.config_flow.async_get_clientsession"),
    ):
        assert await flow._test_url("192.168.0.25", 8080) == result

    assert flow._legacy_api_version is False


async def test_progress_continues_with_entities_step():
    """A working connection leads to the preset step."""
    flow = _make_config_flow()
    done_task = asyncio.get_running_loop().create_future()
    done_task.set_result(None)
    flow._endpoint_discovery_task = done_task
    flow.async_show_progress_done = Mock(return_value="done")

    await flow.async_step_check_connection()

    flow.async_show_progress_done.assert_called_once_with(next_step_id="entities")


async def test_progress_returns_to_user_step_on_error():
    """A failed connection check goes back to the first form with the error."""
    flow = _make_config_flow()
    done_task = asyncio.get_running_loop().create_future()
    done_task.set_result(None)
    flow._endpoint_discovery_task = done_task
    flow._endpoint_discovery_error = "unknown_host"
    flow.async_show_progress_done = Mock(return_value="done")

    await flow.async_step_check_connection()

    flow.async_show_progress_done.assert_called_once_with(next_step_id="user")
    assert flow._pending_user_error == "unknown_host"


async def test_entities_form_offers_preset_and_read_only():
    """The second step has the preset dropdown (recommended) and read-only (off)."""
    flow = _make_config_flow()
    flow.async_show_form = Mock(return_value="form")

    assert await flow.async_step_entities() == "form"

    kwargs = flow.async_show_form.call_args.kwargs
    assert kwargs["step_id"] == "entities"
    schema = kwargs["data_schema"].schema
    markers = {str(key): key for key in schema}
    assert markers[PRESET].default() == PRESET_RECOMMENDED
    assert markers[READ_ONLY].default() is False
    config = schema[markers[PRESET]].config
    assert config["options"] == ["recommended", "all", "none"]
    assert config["mode"] == "dropdown"
    assert config["translation_key"] == PRESET
    assert kwargs["errors"] == {}


async def test_entities_form_warns_about_legacy_api():
    """An API before v1.2 shows the legacy warning."""
    flow = _make_config_flow()
    flow._legacy_api_version = True
    flow.async_show_form = Mock(return_value="form")

    await flow.async_step_entities()

    assert flow.async_show_form.call_args.kwargs["errors"] == {
        "base": "legacy_mode_selected"
    }


@pytest.mark.parametrize("read_only", [True, False])
async def test_entities_step_creates_background_entry(read_only):
    """The entry starts the background discovery with the preset and the mode."""
    flow = _make_config_flow()
    flow.async_create_entry = Mock(return_value="created")

    result = await flow.async_step_entities({PRESET: PRESET_NONE, READ_ONLY: read_only})

    assert result == "created"
    kwargs = flow.async_create_entry.call_args.kwargs
    assert kwargs["title"] == "Boiler"
    assert "options" not in kwargs
    data = kwargs["data"]
    assert data[BACKGROUND_DISCOVERY] is True
    assert data[PRESET] == PRESET_NONE
    assert data[READ_ONLY] is read_only
    assert data[STABLE_ID] == "boiler"
    assert data[MAX_PARALLEL_REQUESTS] == DEFAULT_MAX_PARALLEL_REQUESTS
    assert data[UPDATE_INTERVAL] == DEFAULT_UPDATE_INTERVAL
    for key in (FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT, PENDING_DICT):
        assert key not in data


async def test_entities_step_ignores_input_of_other_steps():
    """Input handed on from the first form shows the form instead of creating the entry."""
    flow = _make_config_flow()
    flow.async_show_form = Mock(return_value="form")
    flow.async_create_entry = Mock()

    assert await flow.async_step_entities(dict(flow.data)) == "form"
    flow.async_create_entry.assert_not_called()


def test_old_selection_step_is_gone():
    """The entity selection of the setup is replaced by the entity editor."""
    assert not hasattr(EtaFlowHandler, "async_step_select_entities")
    assert not hasattr(EtaFlowHandler, "async_step_create_background_entry")


async def test_options_flow_aborts_while_discovery_pending():
    """The options flow refuses to start while the background discovery runs."""
    flow = EtaOptionsFlowHandler()
    flow.hass = MagicMock()
    flow._get_runtime_config = Mock(return_value={BACKGROUND_DISCOVERY: True})
    flow.async_abort = Mock(return_value="aborted")

    assert await flow.async_step_init() == "aborted"
    flow.async_abort.assert_called_once_with(reason="discovery_running")


async def test_discovery_selects_no_writable_entities_in_read_only_mode(
    hass: HomeAssistant,
):
    """In read-only mode the discovery selects everything except writable entities."""
    entry = _add_entry(hass, options={READ_ONLY: True})
    config = {**_runtime_config(entry), READ_ONLY: True}

    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_dicts),
        patch(NOTIFICATION),
        patch(SAVE_TREE),
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)

    data = update_entry.call_args.kwargs["data"]
    assert data[CHOSEN_WRITABLE_SENSORS] == []
    assert data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_1"]
    assert data[WRITABLE_DICT]  # the endpoints are still stored
    # the flag stays in the options
    assert update_entry.call_args.kwargs["options"][READ_ONLY] is True


# boiler temperature (a card role) and a boiler value without a role
_ROLE_URL = "/40/10021/0/11109/0"
_OTHER_URL = "/40/10021/0/0/99999"


async def _fill_role_dicts(
    force_legacy_mode,
    float_dict,
    switches_dict,
    text_dict,
    writable_dict,
    pending_dict,
    progress_callback=None,
    stable_id=None,
    menu_tree=None,
    raw_responses=None,
    unread_endpoints=None,
):
    float_dict["eta_boiler_role"] = _endpoint(_ROLE_URL)
    writable_dict["eta_boiler_role_writable"] = _endpoint(_ROLE_URL)
    float_dict["eta_boiler_other"] = _endpoint(_OTHER_URL)
    text_dict["eta_boiler_text"] = _endpoint(_OTHER_URL, "")
    return True


async def _discover_with(hass: HomeAssistant, data: dict) -> dict:
    entry = _add_entry(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, **data})
    config = _runtime_config(entry)
    with (
        patch(GET_ALL_SENSORS, side_effect=_fill_role_dicts),
        patch(NOTIFICATION),
        patch(SAVE_TREE),
        patch(REMOVE_TREE),
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_run_background_discovery(hass, entry, config)
    return update_entry.call_args.kwargs["data"]


async def test_discovery_preset_recommended(hass: HomeAssistant):
    """Only values with a card role are chosen, sensor and number alike."""
    data = await _discover_with(hass, {PRESET: PRESET_RECOMMENDED})

    assert data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_role"]
    assert data[CHOSEN_WRITABLE_SENSORS] == ["eta_boiler_role_writable"]
    assert data[CHOSEN_TEXT_SENSORS] == []
    assert PRESET not in data
    assert BACKGROUND_DISCOVERY not in data


async def test_discovery_preset_recommended_read_only(hass: HomeAssistant):
    """Read-only mode set in the setup (entry data) drops the number variant."""
    data = await _discover_with(hass, {PRESET: PRESET_RECOMMENDED, READ_ONLY: True})

    assert data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_role"]
    assert data[CHOSEN_WRITABLE_SENSORS] == []
    assert data[READ_ONLY] is True  # stays in the data


async def test_discovery_preset_none(hass: HomeAssistant):
    """Preset none chooses nothing, the endpoints are still stored."""
    data = await _discover_with(hass, {PRESET: PRESET_NONE})

    for key in (
        CHOSEN_FLOAT_SENSORS,
        CHOSEN_SWITCHES,
        CHOSEN_TEXT_SENSORS,
        CHOSEN_WRITABLE_SENSORS,
        CHOSEN_PENDING_SENSORS,
    ):
        assert data[key] == []
    assert set(data[FLOAT_DICT]) == {"eta_boiler_role", "eta_boiler_other"}
    assert PRESET not in data


async def test_discovery_preset_all(hass: HomeAssistant):
    """Preset all chooses every value found."""
    data = await _discover_with(hass, {PRESET: PRESET_ALL})

    assert data[CHOSEN_FLOAT_SENSORS] == ["eta_boiler_role", "eta_boiler_other"]
    assert data[CHOSEN_TEXT_SENSORS] == ["eta_boiler_text"]
    assert data[CHOSEN_WRITABLE_SENSORS] == ["eta_boiler_role_writable"]


@pytest.mark.parametrize(
    ("correct_version", "errors"),
    [
        (True, {}),
        (False, {"base": "legacy_mode_selected"}),
    ],
)
async def test_full_config_flow(
    hass: HomeAssistant,
    enable_custom_integrations,
    correct_version,
    errors,
):
    """Name/host -> connection check -> preset step -> entry, through HA's flow manager."""
    MockConfigEntry(
        domain=DOMAIN,
        title="Other boiler",
        data={CONF_HOST: "192.168.0.26", CONF_NAME: "Other boiler"},
    ).add_to_hass(hass)
    # the integration counts as set up: the new entry only runs the patched
    # async_setup_entry (no frontend needed)
    hass.config.components.add(DOMAIN)
    with (
        patch(API_VERSION_CHECK, AsyncMock(return_value=correct_version)),
        patch(
            "custom_components.eta_webservices.config_flow.async_find_snapshot",
            AsyncMock(return_value=None),
        ),
        patch("asyncio.sleep", AsyncMock()),
        # flows load the integration with its dependencies (frontend, http)
        patch("homeassistant.config_entries.async_process_deps_reqs", AsyncMock()),
        patch(
            "custom_components.eta_webservices.async_setup_entry",
            AsyncMock(return_value=True),
        ),
        patch(
            "custom_components.eta_webservices.async_setup",
            AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        assert result["type"] == "form"
        assert result["step_id"] == "user"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Keller",
                CONF_HOST: "192.168.0.25",
                CONF_PORT: 8080,
                ENABLE_DEBUG_LOGGING: False,
            },
        )
        assert result["type"] == "progress"
        assert result["step_id"] == "check_connection"
        await hass.async_block_till_done()

        result = await hass.config_entries.flow.async_configure(result["flow_id"])
        assert result["type"] == "form"
        assert result["step_id"] == "entities"
        # the legacy warning does not block the setup
        assert result["errors"] == errors

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {PRESET: PRESET_ALL, READ_ONLY: True}
        )
        assert result["type"] == "create_entry"
        assert result["title"] == "Keller"
        data = result["data"]
        assert data[BACKGROUND_DISCOVERY] is True
        assert data[PRESET] == PRESET_ALL
        assert data[READ_ONLY] is True
        assert data[STABLE_ID] == "keller"
        # the option is gone from the form, but stays in the data
        assert data[FORCE_LEGACY_MODE] is False
        assert result["result"].options == {}


async def test_full_config_flow_connection_error(
    hass: HomeAssistant, enable_custom_integrations
):
    """A failed check returns to the first form with the error, once."""
    with (
        patch(
            "custom_components.eta_webservices.config_flow.EtaFlowHandler._test_url",
            AsyncMock(return_value=0),
        ) as test_url,
        patch(
            "custom_components.eta_webservices.config_flow.async_find_snapshot",
            AsyncMock(return_value=None),
        ),
        patch("asyncio.sleep", AsyncMock()),
        patch("homeassistant.config_entries.async_process_deps_reqs", AsyncMock()),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Keller",
                CONF_HOST: "192.168.0.25",
                CONF_PORT: 8080,
                ENABLE_DEBUG_LOGGING: False,
            },
        )
        assert result["type"] == "progress"
        await hass.async_block_till_done()

        result = await hass.config_entries.flow.async_configure(result["flow_id"])

    assert result["type"] == "form"
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_eta_endpoint"}
    test_url.assert_awaited_once()
