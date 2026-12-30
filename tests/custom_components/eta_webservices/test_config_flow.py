"""Unit tests for the config and options flows."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock, PropertyMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices.config_flow import (
    EtaFlowHandler,
    EtaOptionsFlowHandler,
    _decimal_place_candidates,
    _is_invalid_host_input,
    _local_time,
)
from custom_components.eta_webservices.const import (
    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
    BACKGROUND_DISCOVERY,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    ENABLE_DEBUG_LOGGING,
    FLOAT_DICT,
    FORCE_LEGACY_MODE,
    INSTANCE_UUID,
    MAX_PARALLEL_REQUESTS,
    PANEL_DATA,
    PENDING_DICT,
    READ_ONLY,
    RENAME_PENDING_FROM,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.entity_editor.selection import (
    sanitize_selected_entity_ids as _sanitize_selected_entity_ids,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import translation
from homeassistant.util import dt as dt_util

NAMED_ENTRY_DATA = {
    CONF_HOST: "192.168.0.25",
    CONF_NAME: "Boiler Room",
    STABLE_ID: "boiler_room",
}
LEGACY_ENTRY_DATA = {CONF_HOST: "192.168.0.27", STABLE_ID: "192_168_0_25"}
LEGACY_ENTRY_WITHOUT_STABLE_ID = {CONF_HOST: "192.168.0.25"}

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def no_legacy_mode_backup():
    """No backup of the legacy-mode repair, unless a test sets one.

    The flows here run on a mocked hass, which cannot load a store.
    """
    with patch(
        "custom_components.eta_webservices.config_flow.async_load_legacy_mode_backup",
        AsyncMock(return_value=None),
    ) as load:
        yield load


def _make_runtime_config(overrides=None):
    """Return a minimal but complete runtime-config dict."""
    base = {
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 8080,
        CONF_NAME: "Boiler",
        FLOAT_DICT: {},
        SWITCHES_DICT: {},
        TEXT_DICT: {},
        WRITABLE_DICT: {},
        PENDING_DICT: {},
        CHOSEN_FLOAT_SENSORS: [],
        CHOSEN_SWITCHES: [],
        CHOSEN_TEXT_SENSORS: [],
        CHOSEN_WRITABLE_SENSORS: [],
        CHOSEN_PENDING_SENSORS: [],
        FORCE_LEGACY_MODE: False,
        MAX_PARALLEL_REQUESTS: 5,
        UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: [],
        READ_ONLY: False,
    }
    if overrides:
        base.update(overrides)
    return base


def _make_flow(runtime_config=None):
    """Return an EtaOptionsFlowHandler wired up for unit testing."""
    flow = EtaOptionsFlowHandler()
    flow.hass = MagicMock()
    flow.handler = "entry_1"
    flow.flow_id = "options_flow"
    if runtime_config is not None:
        flow._get_runtime_config = Mock(return_value=runtime_config)
    flow.async_abort = Mock(side_effect=lambda reason: f"aborted:{reason}")
    flow.async_show_form = Mock(return_value="form")
    flow.async_create_entry = Mock(return_value="entry_result")
    return flow


def _make_sensor(url="/uri/sensor", unit="°C", value=42.0):
    return {
        "url": url,
        "unit": unit,
        "value": value,  # type: ignore[assignment]
        "endpoint_type": "DEFAULT",
        "friendly_name": "Test sensor",
        "valid_values": None,
    }


def _writable_config(**overrides):
    """Two chosen writable values: one with a number unit, one time value."""
    return _make_runtime_config(
        {
            WRITABLE_DICT: {
                "w_temp": _make_sensor(url="/w1", unit="°C", value=55.0),
                "w_time": _make_sensor(
                    url="/w2", unit=CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT, value=480
                ),
                "w_unchosen": _make_sensor(url="/w3"),
            },
            CHOSEN_WRITABLE_SENSORS: ["w_temp", "w_time"],
            **overrides,
        }
    )


# ---------------------------------------------------------------------------
# _sanitize_selected_entity_ids
# ---------------------------------------------------------------------------


def test_sanitize_selected_entity_ids_removes_cross_category_duplicates():
    """IDs selected in multiple regular sensor groups must be deduplicated."""
    selected_float_sensors = ["a", "b", "a"]
    selected_switches = ["b", "c", "c"]
    selected_text_sensors = ["a", "c", "d", "d"]
    selected_writable_sensors = ["w1", "w1"]
    selected_pending_sensors = ["a", "d", "e", "e"]

    (
        sanitized_float_sensors,
        sanitized_switches,
        sanitized_text_sensors,
        sanitized_writable_sensors,
        sanitized_pending_sensors,
    ) = _sanitize_selected_entity_ids(
        selected_float_sensors,
        selected_switches,
        selected_text_sensors,
        selected_writable_sensors,
        selected_pending_sensors,
    )

    assert sanitized_float_sensors == ["a", "b"]
    assert sanitized_switches == ["c"]
    assert sanitized_text_sensors == ["d"]
    assert sanitized_writable_sensors == ["w1"]
    assert sanitized_pending_sensors == ["e"]


def test_sanitize_selected_entity_ids_keeps_non_overlapping_selections():
    """Selections without overlaps should remain unchanged."""
    selected_float_sensors = ["float_1"]
    selected_switches = ["switch_1"]
    selected_text_sensors = ["text_1"]
    selected_writable_sensors = ["writable_1", "writable_2"]
    selected_pending_sensors = ["pending_1"]

    (
        sanitized_float_sensors,
        sanitized_switches,
        sanitized_text_sensors,
        sanitized_writable_sensors,
        sanitized_pending_sensors,
    ) = _sanitize_selected_entity_ids(
        selected_float_sensors,
        selected_switches,
        selected_text_sensors,
        selected_writable_sensors,
        selected_pending_sensors,
    )

    assert sanitized_float_sensors == selected_float_sensors
    assert sanitized_switches == selected_switches
    assert sanitized_text_sensors == selected_text_sensors
    assert sanitized_writable_sensors == selected_writable_sensors
    assert sanitized_pending_sensors == selected_pending_sensors


def test_is_invalid_host_input_rejects_malformed_hosts():
    """Malformed host inputs must be rejected before discovery starts."""
    assert _is_invalid_host_input(":")
    assert _is_invalid_host_input("%")
    assert _is_invalid_host_input("host name")
    assert _is_invalid_host_input("foo_bar.local")
    assert _is_invalid_host_input("-eta.local")
    assert _is_invalid_host_input("eta-.local")
    assert _is_invalid_host_input("http://172.24.120.210")
    assert _is_invalid_host_input("172.24.120.210/path")
    assert _is_invalid_host_input("[172.24.120.210]")
    assert _is_invalid_host_input("[::")


def test_is_invalid_host_input_accepts_valid_hosts():
    """Normal hostname/IP inputs should be accepted."""
    assert not _is_invalid_host_input("172.24.120.210")
    assert not _is_invalid_host_input("eta.local")
    assert not _is_invalid_host_input("[2001:db8::1]")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("host", "name", "existing_data"),
    [
        (" 192.168.0.25 ", "Other boiler", NAMED_ENTRY_DATA),
        ("192.168.0.26", "Boiler Room", NAMED_ENTRY_DATA),
        ("192.168.0.26", "Boiler-Room", NAMED_ENTRY_DATA),
        ("192.168.0.26", "boiler room", NAMED_ENTRY_DATA),
        ("192.168.0.26", "192.168.0.25", LEGACY_ENTRY_DATA),
        ("192.168.0.26", "192.168.0.25", LEGACY_ENTRY_WITHOUT_STABLE_ID),
    ],
    ids=[
        "duplicate-host",
        "duplicate-name",
        "name-punctuation",
        "name-case",
        "stored-legacy-id",
        "host-derived-legacy-id",
    ],
)
async def test_user_aborts_before_connecting_for_duplicate_entry(
    host, name, existing_data
):
    """A host, name, or stable ID collision blocks setup before connecting."""
    flow = EtaFlowHandler()
    flow.hass = Mock()
    flow.handler = DOMAIN
    flow.flow_id = "eta_setup"
    flow.context = {"source": SOURCE_USER}
    flow.hass.config_entries.async_entries.return_value = [
        SimpleNamespace(data=existing_data)
    ]

    with patch.object(
        flow, "_async_check_connection", new_callable=Mock
    ) as check_connection:
        result = await flow.async_step_user(
            {
                CONF_HOST: host,
                CONF_NAME: name,
                CONF_PORT: 8080,
                ENABLE_DEBUG_LOGGING: False,
            }
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
    check_connection.assert_not_called()
    flow.hass.async_create_task.assert_not_called()


# ---------------------------------------------------------------------------
# options: first step
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_init_offers_remaining_actions():
    """A named entry without writable values or a backup gets the default menu."""
    flow = _make_flow(_make_runtime_config())

    result = await flow.async_step_init()

    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    assert result["menu_options"] == [
        "parallel_requests",
        "sidebar",
        "user_management",
        "plant_data",
    ]


@pytest.mark.asyncio
async def test_init_offers_decimal_places_with_candidates():
    """Chosen writable values with a number unit add the decimal-places action."""
    flow = _make_flow(_writable_config())

    result = await flow.async_step_init()

    assert "decimal_places" in result["menu_options"]


@pytest.mark.asyncio
async def test_init_offers_rename_for_unnamed_entries():
    """The v2 migration is only offered while the entry has no name."""
    config = _make_runtime_config()
    config.pop(CONF_NAME)
    flow = _make_flow(config)

    result = await flow.async_step_init()

    assert "rename_entities" in result["menu_options"]


@pytest.mark.parametrize(
    "step_id",
    [
        "parallel_requests",
        "sidebar",
        "user_management",
        "plant_data",
        "decimal_places",
        "rename_entities",
        "restore_legacy_backup",
        "delete_legacy_backup",
    ],
)
async def test_options_menu_opens_each_step(
    hass: HomeAssistant, enable_custom_integrations, no_legacy_mode_backup, step_id
):
    """Each translated menu choice opens its form through Home Assistant."""
    entry = MockConfigEntry(domain=DOMAIN, data=LEGACY_ENTRY_DATA)
    entry.add_to_hass(hass)
    config = _writable_config()
    config.pop(CONF_NAME)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = config
    hass.data[PANEL_DATA] = {}
    no_legacy_mode_backup.return_value = {"created_at": "2026-12-05T08:30:12+00:00"}

    with patch("homeassistant.config_entries.async_process_deps_reqs", AsyncMock()):
        menu = await hass.config_entries.options.async_init(entry.entry_id)

    assert menu["type"] is FlowResultType.MENU
    assert isinstance(menu["menu_options"], list)
    texts = await translation.async_get_translations(hass, "en", "options", {DOMAIN})
    translation_prefix = f"component.{DOMAIN}.options.step.init"
    assert texts[f"{translation_prefix}.menu_options.{step_id}"]
    if step_id != "rename_entities":
        assert texts[f"{translation_prefix}.menu_option_descriptions.{step_id}"]

    result = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": step_id}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == step_id


def test_decimal_place_candidates():
    """Only chosen writable values without a custom unit apply."""
    assert _decimal_place_candidates(_writable_config()) == ["w_temp"]
    # read-only mode clears the chosen writable values on setup
    assert (
        _decimal_place_candidates(_writable_config(**{CHOSEN_WRITABLE_SENSORS: []}))
        == []
    )
    assert (
        _decimal_place_candidates(
            _writable_config(**{CHOSEN_WRITABLE_SENSORS: ["w_time"]})
        )
        == []
    )
    assert (
        _decimal_place_candidates({WRITABLE_DICT: [], CHOSEN_WRITABLE_SENSORS: ["x"]})
        == []
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", [True, False])
async def test_init_aborts_while_discovering(initial):
    """Saving would reload the entry and cancel a running (re)discovery."""
    config = _make_runtime_config({BACKGROUND_DISCOVERY: True} if initial else {})
    flow = _make_flow(config)

    with patch(
        "custom_components.eta_webservices.config_flow.rediscovery_running",
        return_value=not initial,
    ):
        result = await flow.async_step_init()

    assert result == "aborted:discovery_running"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("step", "user_input"),
    [
        ("async_step_decimal_places", {}),
        ("async_step_parallel_requests", {}),
    ],
)
async def test_saving_aborts_when_rediscovery_started_meanwhile(step, user_input):
    """A rediscovery started after the menu was opened is not cancelled by saving."""
    flow = _make_flow(_writable_config())

    with patch(
        "custom_components.eta_webservices.config_flow.rediscovery_running",
        return_value=True,
    ):
        result = await getattr(flow, step)(user_input)

    assert result == "aborted:discovery_running"
    flow.async_create_entry.assert_not_called()


@pytest.mark.asyncio
async def test_init_aborts_without_runtime_config():
    """An entry that is not loaded cannot be configured."""
    flow = _make_flow()
    flow._get_runtime_config = Mock(return_value=None)

    assert await flow.async_step_init() == "aborted:integration_busy"


# ---------------------------------------------------------------------------
# options: decimal places
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_decimal_places_form():
    """The candidates are offered; the default is the stored list (candidates only)."""
    flow = _make_flow(
        _writable_config(
            **{ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: ["w_temp", "w_time"]}
        )
    )

    assert await flow.async_step_decimal_places() == "form"

    kwargs = flow.async_show_form.call_args.kwargs
    assert kwargs["step_id"] == "decimal_places"
    schema = kwargs["data_schema"].schema
    marker = next(iter(schema))
    assert str(marker) == ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION
    assert marker.default() == ["w_temp"]
    options = schema[marker].config["options"]
    assert [option["value"] for option in options] == ["w_temp"]
    assert options[0]["label"] == "Test sensor (55.0 °C)"


@pytest.mark.asyncio
async def test_decimal_places_saves_and_keeps_other_options():
    """Only the decimal-places list changes; unknown ids are dropped."""
    flow = _make_flow(_writable_config())
    entry = SimpleNamespace(options={UPDATE_INTERVAL: 60, READ_ONLY: False})

    with patch.object(
        type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
    ):
        result = await flow.async_step_decimal_places(
            {ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: ["w_temp", "w_time"]}
        )

    assert result == "entry_result"
    assert flow.async_create_entry.call_args.kwargs["data"] == {
        UPDATE_INTERVAL: 60,
        READ_ONLY: False,
        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: ["w_temp"],
    }


@pytest.fixture
def vienna_time_zone():
    """Use a local time zone other than UTC."""
    old = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Vienna"))
    yield
    dt_util.set_default_time_zone(old)


@pytest.mark.parametrize(
    ("timestamp", "shown"),
    [
        ("2026-12-05T08:30:12.345678+00:00", "2026-12-05 09:30"),
        ("2026-07-05T08:30:12+00:00", "2026-07-05 10:30"),
        ("2026-12-05T08:30:12", "2026-12-05 09:30"),
        ("garbage", None),
        ("", None),
        (None, None),
    ],
)
def test_local_time(vienna_time_zone, timestamp, shown):
    """Times are shown in the local time zone; without a zone they are UTC."""
    assert _local_time(timestamp) == shown


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("info", "collected_at", "last", "collected"),
    [
        (
            {
                "code": "ABC234",
                "last_upload_id": "up-1",
                "last_upload_at": "2026-12-04T17:05:00+00:00",
            },
            "2026-12-05T08:30:12.345678+00:00",
            "up-1 (2026-12-04 18:05)",
            "2026-12-05 09:30",
        ),
        ({"code": "ABC234", "last_upload_id": None}, None, "–", "–"),
    ],
)
async def test_plant_data_shows_local_times(
    vienna_time_zone, info, collected_at, last, collected
):
    """The plant data step shows the last upload and raw data collection locally."""
    flow = _make_flow(_make_runtime_config({INSTANCE_UUID: "uuid-1"}))
    entry = SimpleNamespace(entry_id="entry_1", options={})

    with (
        patch.object(
            type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
        ),
        patch(
            "custom_components.eta_webservices.config_flow.async_get_upload_info",
            AsyncMock(return_value=info),
        ),
        patch(
            "custom_components.eta_webservices.config_flow.async_get_raw_data_collected_at",
            AsyncMock(return_value=collected_at),
        ) as get_collected,
    ):
        assert await flow.async_step_plant_data() == "form"

    get_collected.assert_awaited_once_with(flow.hass, "entry_1")
    placeholders = flow.async_show_form.call_args.kwargs["description_placeholders"]
    assert placeholders == {
        "uuid": "uuid-1",
        "code": "ABC234",
        "last": last,
        "collected": collected,
    }


def test_old_selection_steps_are_gone():
    """Selecting and rediscovering moved to the entity editor."""
    for name in (
        "async_step_user",
        "async_step_advanced_options",
        "async_step_prepare_entities",
        "_prepare_data_structures",
        "_update_sensor_values",
    ):
        assert not hasattr(EtaOptionsFlowHandler, name)


# ---------------------------------------------------------------------------
# async_step_parallel_requests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_parallel_requests_step_shows_form_with_both_fields():
    """No user_input → shows form containing MAX_PARALLEL_REQUESTS and UPDATE_INTERVAL."""
    config = _make_runtime_config()
    flow = _make_flow(config)
    flow.async_show_form = Mock(return_value="form_result")

    result = await flow.async_step_parallel_requests(user_input=None)

    assert result == "form_result"
    schema_keys = {
        str(k) for k in flow.async_show_form.call_args.kwargs["data_schema"].schema
    }
    assert MAX_PARALLEL_REQUESTS in schema_keys
    assert UPDATE_INTERVAL in schema_keys


@pytest.mark.asyncio
async def test_parallel_requests_step_saves_update_interval():
    """User submits → update_interval integer is stored in the options entry data."""
    config = _make_runtime_config()
    flow = _make_flow(config)
    flow.async_create_entry = Mock(return_value="entry_result")

    result = await flow.async_step_parallel_requests(
        user_input={MAX_PARALLEL_REQUESTS: "5", UPDATE_INTERVAL: "30"}
    )

    assert result == "entry_result"
    saved_data = flow.async_create_entry.call_args.kwargs["data"]
    assert saved_data[UPDATE_INTERVAL] == 30


@pytest.mark.asyncio
async def test_parallel_requests_step_aborts_when_no_runtime_config():
    """_get_runtime_config returns None → step aborts immediately."""
    flow = EtaOptionsFlowHandler()
    flow._get_runtime_config = Mock(return_value=None)
    flow.async_abort = Mock(return_value="aborted")

    result = await flow.async_step_parallel_requests(user_input=None)

    assert result == "aborted"


# ---------------------------------------------------------------------------
# async_step_rename_entities
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "existing_data"),
    [
        (" Boiler Room ", NAMED_ENTRY_DATA),
        ("Boiler-Room", NAMED_ENTRY_DATA),
        ("boiler room", NAMED_ENTRY_DATA),
        ("192.168.0.25", LEGACY_ENTRY_DATA),
        ("192.168.0.25", LEGACY_ENTRY_WITHOUT_STABLE_ID),
    ],
    ids=[
        "name-whitespace",
        "name-punctuation",
        "name-case",
        "stored-legacy-id",
        "host-derived-legacy-id",
    ],
)
async def test_rename_entities_aborts_for_duplicate_entry(name, existing_data):
    """A legacy entry cannot take another entry's name slug or stable ID."""
    entry = SimpleNamespace(data={CONF_HOST: "192.168.80.100"}, options={})
    flow = _make_flow()
    flow.hass.config_entries.async_entries.return_value = [
        entry,
        SimpleNamespace(data=existing_data),
    ]

    with patch.object(
        type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
    ):
        result = await flow.async_step_rename_entities(user_input={CONF_NAME: name})

    assert result == "aborted:single_instance_allowed"
    flow.hass.config_entries.async_update_entry.assert_not_called()
    flow.async_create_entry.assert_not_called()


@pytest.mark.asyncio
async def test_rename_entities_can_keep_its_own_stable_id():
    """A legacy entry can choose a name that keeps its existing stable ID."""
    entry = SimpleNamespace(data=LEGACY_ENTRY_DATA, options={})
    flow = _make_flow()
    flow.hass.config_entries.async_entries.return_value = [entry]

    with patch.object(
        type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
    ):
        result = await flow.async_step_rename_entities({CONF_NAME: "192.168.0.25"})

    assert result == "entry_result"
    saved = flow.hass.config_entries.async_update_entry.call_args.kwargs["data"]
    assert saved[CONF_NAME] == "192.168.0.25"
    assert saved[STABLE_ID] == LEGACY_ENTRY_DATA[STABLE_ID]


@pytest.mark.asyncio
async def test_rename_entities_folds_options_into_data():
    """The rename keeps a selection held in the options and ignores a stale id.

    The entity editor and older pending promotions keep the selection (and once
    also a copy of the stable id) in entry.options, which setup merges over
    entry.data.
    """
    old_uid = "eta_192_168_80_100_40_10021_0_0_12161"
    added_uid = "eta_192_168_80_100_121_10101_0_0_12241"
    entry = SimpleNamespace(
        data={
            CONF_HOST: "192.168.80.100",
            CONF_PORT: 8080,
            STABLE_ID: "192_168_80_100",
            FLOAT_DICT: {old_uid: _make_sensor()},
            CHOSEN_FLOAT_SENSORS: [old_uid],
        },
        options={
            STABLE_ID: "192_168_80_100",
            UPDATE_INTERVAL: 60,
            FLOAT_DICT: {
                old_uid: _make_sensor(),
                added_uid: _make_sensor(url="/added"),
            },
            CHOSEN_FLOAT_SENSORS: [old_uid, added_uid],
        },
    )
    flow = _make_flow()
    flow.async_create_entry = Mock(return_value="entry_result")
    flow.hass.config_entries.async_entries.return_value = [
        entry,
        SimpleNamespace(data={CONF_HOST: "192.168.80.101", CONF_NAME: "Other ETA"}),
    ]

    with patch.object(
        type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
    ):
        result = await flow.async_step_rename_entities(user_input={CONF_NAME: "Eta"})

    assert result == "entry_result"
    update = flow.hass.config_entries.async_update_entry
    assert update.call_count == 1
    kwargs = update.call_args.kwargs
    assert kwargs["options"] == {}
    assert kwargs["title"] == "Eta"
    saved = kwargs["data"]
    assert saved[STABLE_ID] == "eta"
    assert saved[CONF_NAME] == "Eta"
    assert saved[RENAME_PENDING_FROM] == "192_168_80_100"
    assert saved[UPDATE_INTERVAL] == 60
    assert saved[CHOSEN_FLOAT_SENSORS] == [
        "eta_eta_40_10021_0_0_12161",
        "eta_eta_121_10101_0_0_12241",
    ]
    assert list(saved[FLOAT_DICT]) == [
        "eta_eta_40_10021_0_0_12161",
        "eta_eta_121_10101_0_0_12241",
    ]
    assert flow.async_create_entry.call_args.kwargs["data"] == {}


@pytest.mark.asyncio
async def test_rename_entities_rekeys_decimal_places():
    """The decimal-places list holds unique_ids, so it is re-keyed as well."""
    uid = "eta_192_168_80_100_40_10021_0_0_12161_writable"
    entry = SimpleNamespace(
        data={
            CONF_HOST: "192.168.80.100",
            CONF_PORT: 8080,
            STABLE_ID: "192_168_80_100",
            WRITABLE_DICT: {uid: _make_sensor()},
            CHOSEN_WRITABLE_SENSORS: [uid],
        },
        options={ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: [uid]},
    )
    flow = _make_flow()

    with patch.object(
        type(flow), "config_entry", new_callable=PropertyMock, return_value=entry
    ):
        await flow.async_step_rename_entities(user_input={CONF_NAME: "Eta"})

    saved = flow.hass.config_entries.async_update_entry.call_args.kwargs["data"]
    assert saved[ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION] == [
        "eta_eta_40_10021_0_0_12161_writable"
    ]


@pytest.mark.asyncio
async def test_parallel_requests_step_keeps_read_only():
    """Saving the request settings keeps read-only mode."""
    flow = _make_flow(_make_runtime_config({READ_ONLY: True}))
    flow.async_create_entry = Mock(return_value="entry_result")

    await flow.async_step_parallel_requests(
        user_input={MAX_PARALLEL_REQUESTS: "5", UPDATE_INTERVAL: "30"}
    )

    assert flow.async_create_entry.call_args.kwargs["data"][READ_ONLY] is True
