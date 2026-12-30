"""Tests for the read-only mode."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import ClientSession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices.api import EtaAPI, EtaReadOnlyError
from custom_components.eta_webservices.binary_sensor import (
    EtaBinarySensor,
    async_setup_entry as binary_sensor_async_setup_entry,
)
from custom_components.eta_webservices.const import (
    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    DOMAIN,
    ERROR_UPDATE_COORDINATOR,
    FLOAT_DICT,
    READ_ONLY,
    SENSOR_UPDATE_COORDINATOR,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
    WRITABLE_UPDATE_COORDINATOR,
)
from custom_components.eta_webservices.number import (
    async_setup_entry as number_async_setup_entry,
)
from custom_components.eta_webservices.plant_card.topology import async_get_topology
from custom_components.eta_webservices.sensor import (
    async_setup_entry as sensor_async_setup_entry,
)
from custom_components.eta_webservices.services import async_setup_services
from custom_components.eta_webservices.switch import (
    EtaSwitch,
    async_setup_entry as switch_async_setup_entry,
)
from custom_components.eta_webservices.time import (
    async_setup_entry as time_async_setup_entry,
)
from custom_components.eta_webservices.utils.read_only import (
    apply_read_only,
    async_remove_mode_leftovers,
    is_read_only,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

SUCCESS = '<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success/></eta>'


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


def _api(read_only: bool) -> tuple[EtaAPI, AsyncMock]:
    session = AsyncMock(spec=ClientSession)
    response = AsyncMock()
    response.text = AsyncMock(return_value=SUCCESS)
    session.post = AsyncMock(return_value=response)
    return EtaAPI(session, "192.168.0.1", 8080, read_only=read_only), session


@pytest.mark.parametrize(
    "write",
    [
        lambda api: api.write_endpoint("/120/10101/0/0/12132", value=300),
        lambda api: api.write_endpoint("/120/10101/12113/0/1082", begin=4, end=8),
        lambda api: api.set_switch_state("/120/10101/0/0/12080", 1803),
    ],
)
async def test_api_writes_fail_in_read_only_mode(write):
    """Every write raises before anything is sent to the terminal."""
    api, session = _api(read_only=True)

    with pytest.raises(EtaReadOnlyError) as err:
        await write(api)

    session.post.assert_not_called()
    assert err.value.translation_domain == DOMAIN
    assert err.value.translation_key == "read_only_mode"
    assert isinstance(err.value, HomeAssistantError)


async def test_api_writes_work_without_read_only_mode():
    """The default still writes."""
    api, session = _api(read_only=False)

    assert await api.write_endpoint("/120/10101/0/0/12132", value=300) is True
    assert await api.set_switch_state("/120/10101/0/0/12080", 1803) is True
    assert session.post.await_count == 2


async def test_api_is_read_only_by_default():
    """A client that does not ask for write access cannot write."""
    session = AsyncMock(spec=ClientSession)
    api = EtaAPI(session, "192.168.0.1", 8080)

    with pytest.raises(EtaReadOnlyError):
        await api.write_endpoint("/120/10101/0/0/12132", value=300)

    session.post.assert_not_called()


def test_read_only_error_message_outside_home_assistant():
    """The error reads well in logs, without the translation cache."""
    assert str(EtaReadOnlyError()) == (
        "Read-only mode is on: writing to the ETA terminal is disabled."
    )


async def test_post_request_refused_in_read_only_mode():
    """The low-level POST refuses too, for writes that bypass EtaAPI."""
    session = AsyncMock(spec=ClientSession)
    client = APIClient(session, "192.168.0.1", 8080, read_only=True)

    with pytest.raises(EtaReadOnlyError):
        await client.post_request("/user/var/1", {"value": 1})

    session.post.assert_not_called()


# ---------------------------------------------------------------------------
# runtime config and platforms
# ---------------------------------------------------------------------------


def test_is_and_apply_read_only():
    """The flag drops the writable selection at runtime, nothing else."""
    config = {CHOSEN_WRITABLE_SENSORS: ["w"], CHOSEN_SWITCHES: ["s"]}
    apply_read_only(config)
    assert config[CHOSEN_WRITABLE_SENSORS] == ["w"]
    assert not is_read_only(config)

    config[READ_ONLY] = True
    apply_read_only(config)
    assert is_read_only(config)
    assert config[CHOSEN_WRITABLE_SENSORS] == []
    assert config[CHOSEN_SWITCHES] == ["s"]


def _platform_config(fixture: dict, read_only: bool) -> dict:
    writable_dict = fixture["writable_dict"]
    writable_coordinator = MagicMock()
    writable_coordinator.data = {
        info["url"]: "00:00"
        if info["unit"] == CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT
        else 0
        for info in writable_dict.values()
    }
    sensor_coordinator = MagicMock()
    sensor_coordinator.data = {}
    error_coordinator = MagicMock()
    error_coordinator.data = []
    config = {
        CONF_HOST: "192.168.0.25",
        CONF_PORT: 9091,
        WRITABLE_DICT: writable_dict,
        FLOAT_DICT: fixture["float_dict"],
        SWITCHES_DICT: fixture["switches_dict"],
        TEXT_DICT: fixture["text_dict"],
        CHOSEN_FLOAT_SENSORS: list(fixture["float_dict"]),
        CHOSEN_SWITCHES: list(fixture["switches_dict"]),
        CHOSEN_TEXT_SENSORS: list(fixture["text_dict"]),
        CHOSEN_WRITABLE_SENSORS: list(writable_dict),
        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: [],
        SENSOR_UPDATE_COORDINATOR: sensor_coordinator,
        WRITABLE_UPDATE_COORDINATOR: writable_coordinator,
        ERROR_UPDATE_COORDINATOR: error_coordinator,
        READ_ONLY: read_only,
    }
    apply_read_only(config)  # as async_setup_entry does
    return config


async def _setup_platforms(hass: HomeAssistant, config: dict) -> dict[str, list]:
    entry = MockConfigEntry(domain=DOMAIN, entry_id="ro_entry")
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = config
    added: dict[str, list] = {}

    def collector(name):
        def add(entities, **_):
            added.setdefault(name, []).extend(entities)

        return add

    with (
        patch("custom_components.eta_webservices.number.async_get_current_platform"),
        patch("custom_components.eta_webservices.sensor.async_get_current_platform"),
        patch("custom_components.eta_webservices.entity.async_get_clientsession"),
    ):
        await number_async_setup_entry(hass, entry, collector("number"))
        await sensor_async_setup_entry(hass, entry, collector("sensor"))
        await time_async_setup_entry(hass, entry, collector("time"))
        await switch_async_setup_entry(hass, entry, collector("switch"))
        await binary_sensor_async_setup_entry(hass, entry, collector("binary"))
    return added


async def test_platforms_in_read_only_mode(hass: HomeAssistant, load_fixture):
    """All switches become binary sensors, no writable entities are created."""
    fixture = load_fixture("api_assignment_reference_values_v12.json")

    added = await _setup_platforms(hass, _platform_config(fixture, read_only=True))

    assert added.get("switch", []) == []
    assert added.get("number", []) == []
    assert added.get("time", []) == []
    binary = [e for e in added["binary"] if isinstance(e, EtaBinarySensor)]
    assert {e.unique_id for e in binary} == set(fixture["switches_dict"])
    writable_ids = set(fixture["writable_dict"])
    assert not [e for e in added["sensor"] if e.unique_id in writable_ids]


async def test_platforms_without_read_only_mode(hass: HomeAssistant, load_fixture):
    """Without the flag, writable switches stay switches."""
    fixture = load_fixture("api_assignment_reference_values_v12.json")
    writable_switches = {
        uid for uid, e in fixture["switches_dict"].items() if e["is_writable"]
    }

    added = await _setup_platforms(hass, _platform_config(fixture, read_only=False))

    assert {e.unique_id for e in added["switch"]} == writable_switches
    assert added["number"]
    binary = [e for e in added["binary"] if isinstance(e, EtaBinarySensor)]
    assert {e.unique_id for e in binary} == (
        set(fixture["switches_dict"]) - writable_switches
    )


# ---------------------------------------------------------------------------
# registry leftovers
# ---------------------------------------------------------------------------

_SWITCH = {"url": "/1", "is_writable": True}
_FIXED_SWITCH = {"url": "/2", "is_writable": False}
_LEFTOVER_CONFIG = {
    SWITCHES_DICT: {"sw": _SWITCH, "fixed": _FIXED_SWITCH},
    WRITABLE_DICT: {"w_writable": {"url": "/3"}, "slot_writable": {"url": "/4"}},
    FLOAT_DICT: {"f": {"url": "/5"}},
}


def _registry_entities(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    registry = er.async_get(hass)
    rows = [
        ("switch", "sw"),
        ("binary_sensor", "sw"),
        ("binary_sensor", "fixed"),
        ("number", "w_writable"),
        ("sensor", "slot_writable"),
        ("sensor", "f"),
    ]
    return {
        row: registry.async_get_or_create(
            row[0], DOMAIN, row[1], config_entry=entry
        ).entity_id
        for row in rows
    }


def _left(hass: HomeAssistant, ids: dict) -> set:
    registry = er.async_get(hass)
    return {row for row, entity_id in ids.items() if registry.async_get(entity_id)}


async def test_leftovers_removed_when_read_only_turns_on(hass: HomeAssistant):
    """Switches and writable entities of the writable mode go."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    ids = _registry_entities(hass, entry)

    removed = async_remove_mode_leftovers(
        hass, entry.entry_id, {**_LEFTOVER_CONFIG, READ_ONLY: True}
    )

    assert removed == 3
    assert _left(hass, ids) == {
        ("binary_sensor", "sw"),
        ("binary_sensor", "fixed"),
        ("sensor", "f"),
    }


async def test_leftovers_removed_when_read_only_turns_off(hass: HomeAssistant):
    """Binary sensors of writable switches go; fixed binary sensors stay."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    ids = _registry_entities(hass, entry)

    removed = async_remove_mode_leftovers(hass, entry.entry_id, _LEFTOVER_CONFIG)

    assert removed == 1
    assert ("binary_sensor", "sw") not in _left(hass, ids)
    assert ("binary_sensor", "fixed") in _left(hass, ids)
    assert ("number", "w_writable") in _left(hass, ids)


# ---------------------------------------------------------------------------
# entity writes, service, card
# ---------------------------------------------------------------------------


async def test_entity_writes_fail_in_read_only_mode(hass: HomeAssistant):
    """An entity created before the mode changed cannot write either."""
    coordinator = MagicMock()
    coordinator.data = {}
    endpoint = {
        "url": "/120/10101/0/0/12080",
        "friendly_name": "HK > Ein/Aus",
        "valid_values": {"on_value": 1803, "off_value": 1802},
        "unit": "",
        "value": "Ein",
        "endpoint_type": "TEXT",
        "is_writable": True,
        "is_invalid": False,
    }
    config = {CONF_HOST: "1.2.3.4", CONF_PORT: 8080, READ_ONLY: True}

    with patch("custom_components.eta_webservices.entity.async_get_clientsession"):
        switch = EtaSwitch(config, hass, "eta_x_sw", endpoint, coordinator)

    assert switch._create_eta_client()._http.read_only is True
    with pytest.raises(EtaReadOnlyError):
        await switch.async_turn_on()


async def _setup_write_service(hass: HomeAssistant, *entries: tuple[str, dict]):
    """Register the service and add loaded entries with the given config."""
    created = []
    for host, extra in entries:
        entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: host})
        entry.add_to_hass(hass)
        entry.mock_state(hass, ConfigEntryState.LOADED)
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
            CONF_HOST: host,
            CONF_PORT: 8080,
            **extra,
        }
        created.append(entry)
    await async_setup_services(hass)
    return created


async def test_write_value_service_fails_in_read_only_mode(hass: HomeAssistant):
    """The raw write service refuses with the translated read-only error."""
    session = AsyncMock(spec=ClientSession)

    with patch(
        "custom_components.eta_webservices.services.async_get_clientsession",
        return_value=session,
    ):
        await _setup_write_service(hass, ("1.2.3.4", {READ_ONLY: True}))
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(
                DOMAIN,
                "write_value",
                {"endpoint_url": "/120/10101/0/0/12132", "value": "1"},
                blocking=True,
            )

    assert err.value.translation_key == "read_only_mode"
    session.post.assert_not_called()


async def test_write_value_service_targets_selected_instance(hass: HomeAssistant):
    """With several instances the write goes to the one named in the call."""
    hosts = []

    class FakeEtaAPI:
        def __init__(self, session, host, port, **kwargs):
            hosts.append(host)

        async def write_endpoint(self, *args):
            return True

    with patch("custom_components.eta_webservices.services.EtaAPI", FakeEtaAPI):
        first, second = await _setup_write_service(
            hass, ("1.1.1.1", {}), ("2.2.2.2", {})
        )
        for entry in (first, second, first):
            await hass.services.async_call(
                DOMAIN,
                "write_value",
                {
                    "config_entry_id": entry.entry_id,
                    "endpoint_url": "/120/10101/0/0/12132",
                    "value": "1",
                },
                blocking=True,
            )

    assert hosts == ["1.1.1.1", "2.2.2.2", "1.1.1.1"]


async def test_write_value_service_requires_instance_if_ambiguous(
    hass: HomeAssistant,
):
    """Without an id, several loaded instances are an error, not a guess."""
    with patch("custom_components.eta_webservices.services.EtaAPI") as api:
        await _setup_write_service(hass, ("1.1.1.1", {}), ("2.2.2.2", {}))
        with pytest.raises(ServiceValidationError) as err:
            await hass.services.async_call(
                DOMAIN,
                "write_value",
                {"endpoint_url": "/120/10101/0/0/12132", "value": "1"},
                blocking=True,
            )

    assert err.value.translation_key == "service_entry_required"
    api.assert_not_called()


async def test_write_value_service_unknown_instance(hass: HomeAssistant):
    """An id that is not a loaded instance is rejected."""
    await _setup_write_service(hass, ("1.1.1.1", {}))
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "write_value",
            {
                "config_entry_id": "nope",
                "endpoint_url": "/120/10101/0/0/12132",
                "value": "1",
            },
            blocking=True,
        )

    assert err.value.translation_key == "service_entry_not_found"


async def test_topology_reports_read_only(hass: HomeAssistant):
    """The card gets the flag and hides its controls."""
    plain = MockConfigEntry(domain=DOMAIN, title="A", data={CONF_HOST: "1.1.1.1"})
    read_only = MockConfigEntry(
        domain=DOMAIN,
        title="B",
        data={CONF_HOST: "2.2.2.2"},
        options={READ_ONLY: True},
    )
    plain.add_to_hass(hass)
    read_only.add_to_hass(hass)

    result = {entry["title"]: entry for entry in async_get_topology(hass)}

    assert result["A"]["read_only"] is False
    assert result["B"]["read_only"] is True
