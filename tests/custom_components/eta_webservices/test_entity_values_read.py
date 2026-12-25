"""Tests for the one-off value read of the entity editor (entity_values/read)."""

import asyncio
import copy
from unittest.mock import patch

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
import xmltodict

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices.const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    DOMAIN,
    FLOAT_DICT,
    PENDING_DICT,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.entity_editor import value_read
from custom_components.eta_webservices.entity_editor.menu_tree import (
    async_load_menu_tree,
    async_remove_menu_tree,
    async_save_menu_tree,
    async_save_values,
)
from custom_components.eta_webservices.entity_editor.websocket import (
    async_register_commands,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

BASE = "http://1.2.3.4:8080"
READ = f"{DOMAIN}/entity_values/read"

# in the endpoint dicts, but not chosen as an entity
UNSELECTED_FLOAT = "/120/10111/0/0/12169"  # 750, scaleFactor 10, °C
DECIMAL = "/40/10021/0/0/12170"  # 80, scaleFactor 100, bar
TEXT = "/40/10211/0/11133/0"  # strValue "Aus"
# in the menu, but in no endpoint dict at all
NOT_DISCOVERED = "/120/10241/0/0/14273"  # unit "", strValue "xxx"
# a fub: the terminal answers with an error
FUB = "/40/10021"

DICT_NAMES = {
    "float_dict": FLOAT_DICT,
    "switches_dict": SWITCHES_DICT,
    "text_dict": TEXT_DICT,
    "writable_dict": WRITABLE_DICT,
    "pending_dict": PENDING_DICT,
}


@pytest.fixture
def endpoint_data(load_fixture):
    """Return the recorded responses of the reference terminal, by path."""
    return load_fixture("api_endpoint_data.json")


@pytest.fixture
async def entry(hass: HomeAssistant, load_fixture, endpoint_data):
    """A loaded entry with the reference data, few chosen, and a stored tree."""
    reference = load_fixture("api_assignment_reference_values_v12.json")
    config = {key: reference[name] for name, key in DICT_NAMES.items()}
    config[CHOSEN_FLOAT_SENSORS] = list(config[FLOAT_DICT])[:3]
    config[CHOSEN_SWITCHES] = []
    config[CHOSEN_TEXT_SENSORS] = []
    config[CHOSEN_WRITABLE_SENSORS] = []
    config[CHOSEN_PENDING_SENSORS] = []
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={CONF_HOST: "1.2.3.4", CONF_PORT: 8080, **config},
        options={UPDATE_INTERVAL: 60},
    )
    entry.add_to_hass(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        **entry.data,
        REQUEST_SEMAPHORE: asyncio.Semaphore(2),
    }
    tree = APIClient.build_menu_tree(xmltodict.parse(endpoint_data["/user/menu"]))
    await async_save_menu_tree(hass, entry.entry_id, tree, "2026-12-01T10:00:00+00:00")
    async_register_commands(hass)
    return entry


def _serve(aioclient_mock: AiohttpClientMocker, endpoint_data, *uris, **kwargs):
    for uri in uris:
        path = f"/user/var/{uri}"
        if kwargs:
            aioclient_mock.get(f"{BASE}{path}", **kwargs)
        else:
            aioclient_mock.get(f"{BASE}{path}", text=endpoint_data[path])


async def _call(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


def _by_uri(res):
    assert res["success"], res
    return {item["uri"]: item for item in res["result"]["results"]}


def _methods(aioclient_mock: AiohttpClientMocker) -> set[str]:
    return {call[0].upper() for call in aioclient_mock.mock_calls}


async def test_read_unselected_values(
    hass: HomeAssistant, hass_ws_client, entry, endpoint_data, aioclient_mock
):
    """Values without an entity are read fresh: number, decimal and text values."""
    _serve(
        aioclient_mock, endpoint_data, UNSELECTED_FLOAT, DECIMAL, TEXT, NOT_DISCOVERED
    )
    registry = er.async_get(hass)
    entities_before = len(registry.entities)
    data, options = copy.deepcopy(dict(entry.data)), copy.deepcopy(dict(entry.options))
    stored_before = await async_load_menu_tree(hass, entry.entry_id)
    before = dt_util.utcnow()
    client = await hass_ws_client(hass)

    res = await _call(
        client,
        type=READ,
        entry_id=entry.entry_id,
        uris=[UNSELECTED_FLOAT, DECIMAL, TEXT, NOT_DISCOVERED],
    )

    results = _by_uri(res)
    assert res["result"]["entry_id"] == entry.entry_id
    assert [item["uri"] for item in res["result"]["results"]] == [
        UNSELECTED_FLOAT,
        DECIMAL,
        TEXT,
        NOT_DISCOVERED,
    ]
    assert results[UNSELECTED_FLOAT] | {"fetched_at": None} == {
        "uri": UNSELECTED_FLOAT,
        "value": 75,
        "unit": "°C",
        "fetched_at": None,
    }
    assert results[DECIMAL]["value"] == pytest.approx(0.8)
    assert results[DECIMAL]["unit"] == "bar"
    assert results[TEXT]["value"] == "Aus"
    assert results[TEXT]["unit"] is None
    assert results[NOT_DISCOVERED]["value"] == "xxx"
    for item in results.values():
        assert "error" not in item
        assert dt_util.parse_datetime(item["fetched_at"]) >= before

    # four GETs, nothing else: no writes, entities, options or stored values
    assert aioclient_mock.call_count == 4
    assert _methods(aioclient_mock) == {"GET"}
    assert len(registry.entities) == entities_before
    assert dict(entry.data) == data
    assert dict(entry.options) == options
    assert await async_load_menu_tree(hass, entry.entry_id) == stored_before


async def test_read_unknown_uris(
    hass: HomeAssistant, hass_ws_client, entry, endpoint_data, aioclient_mock
):
    """URIs outside the menu tree are refused one by one and never requested."""
    _serve(aioclient_mock, endpoint_data, UNSELECTED_FLOAT)
    unknown = [
        "/999/1/0/0/1",  # numeric, but not on this plant
        "/user/api",
        "../menu",
        f"{UNSELECTED_FLOAT}?x=1",
        "http://5.6.7.8/user/var/120",
        "",
    ]
    client = await hass_ws_client(hass)

    res = await _call(
        client, type=READ, entry_id=entry.entry_id, uris=[*unknown, UNSELECTED_FLOAT]
    )

    results = _by_uri(res)
    for uri in unknown:
        assert results[uri]["error"] == "unknown_uri"
        assert "value" not in results[uri]
    assert results[UNSELECTED_FLOAT]["value"] == 75
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [
        f"{BASE}/user/var/{UNSELECTED_FLOAT}"
    ]


async def test_read_errors_per_uri(
    hass: HomeAssistant, hass_ws_client, entry, endpoint_data, aioclient_mock
):
    """Each failed value gets its own error; the others are still read."""
    _serve(aioclient_mock, endpoint_data, UNSELECTED_FLOAT, FUB)
    _serve(aioclient_mock, endpoint_data, DECIMAL, exc=ClientConnectionError())
    _serve(aioclient_mock, endpoint_data, TEXT, exc=TimeoutError())
    client = await hass_ws_client(hass)

    res = await _call(
        client,
        type=READ,
        entry_id=entry.entry_id,
        uris=[UNSELECTED_FLOAT, FUB, DECIMAL, TEXT],
    )

    results = _by_uri(res)
    assert results[UNSELECTED_FLOAT]["value"] == 75
    assert results[FUB]["error"] == "invalid_response"
    assert results[DECIMAL]["error"] == "request_failed"
    assert results[TEXT]["error"] == "timeout"
    for uri in (FUB, DECIMAL, TEXT):
        assert results[uri]["message"]
        assert "value" not in results[uri]


async def test_read_deadline_partial(
    hass: HomeAssistant, hass_ws_client, entry, endpoint_data, aioclient_mock
):
    """A value not read by the deadline is a timeout, never a stored value."""
    await async_save_values(
        hass, entry.entry_id, {DECIMAL: 0.5}, "2026-12-01T11:00:00+00:00"
    )
    stored_before = await async_load_menu_tree(hass, entry.entry_id)

    async def hang(method, url, data):
        await asyncio.sleep(60)
        return AiohttpClientMockResponse(method, url)

    _serve(aioclient_mock, endpoint_data, UNSELECTED_FLOAT)
    _serve(aioclient_mock, endpoint_data, DECIMAL, side_effect=hang)
    client = await hass_ws_client(hass)

    with patch.object(value_read, "READ_DEADLINE", 0.2):
        res = await _call(
            client, type=READ, entry_id=entry.entry_id, uris=[DECIMAL, UNSELECTED_FLOAT]
        )

    results = _by_uri(res)
    assert results[UNSELECTED_FLOAT]["value"] == 75
    assert results[DECIMAL]["error"] == "timeout"
    assert "value" not in results[DECIMAL]
    assert await async_load_menu_tree(hass, entry.entry_id) == stored_before


async def test_read_batch_limit(
    hass: HomeAssistant, hass_ws_client, entry, aioclient_mock
):
    """More than MAX_READ_URIS, or none, is refused as a whole."""
    client = await hass_ws_client(hass)

    too_many = [f"/120/1/0/0/{i}" for i in range(value_read.MAX_READ_URIS + 1)]
    res = await _call(client, type=READ, entry_id=entry.entry_id, uris=too_many)
    assert res["error"]["code"] == "invalid_format"

    res = await _call(client, type=READ, entry_id=entry.entry_id, uris=[])
    assert res["error"]["code"] == "invalid_format"
    assert aioclient_mock.call_count == 0


async def test_read_duplicates_once(
    hass: HomeAssistant, hass_ws_client, entry, endpoint_data, aioclient_mock
):
    """A URI given twice is requested and answered once."""
    _serve(aioclient_mock, endpoint_data, UNSELECTED_FLOAT)
    client = await hass_ws_client(hass)

    res = await _call(
        client, type=READ, entry_id=entry.entry_id, uris=[UNSELECTED_FLOAT] * 2
    )

    assert len(res["result"]["results"]) == 1
    assert aioclient_mock.call_count == 1


async def test_read_admin_only(
    hass: HomeAssistant,
    hass_ws_client,
    hass_read_only_access_token,
    entry,
    aioclient_mock,
):
    """Users without admin rights cannot read values."""
    client = await hass_ws_client(hass, hass_read_only_access_token)

    res = await _call(
        client, type=READ, entry_id=entry.entry_id, uris=[UNSELECTED_FLOAT]
    )

    assert res["error"]["code"] == "unauthorized"
    assert aioclient_mock.call_count == 0


async def test_read_entry_errors(
    hass: HomeAssistant, hass_ws_client, entry, aioclient_mock
):
    """Unknown, foreign, unloaded entries and a missing tree read nothing."""
    client = await hass_ws_client(hass)

    res = await _call(client, type=READ, entry_id="nope", uris=[UNSELECTED_FLOAT])
    assert res["error"]["code"] == "not_found"

    other = MockConfigEntry(domain="other_domain")
    other.add_to_hass(hass)
    res = await _call(
        client, type=READ, entry_id=other.entry_id, uris=[UNSELECTED_FLOAT]
    )
    assert res["error"]["code"] == "not_found"

    # no stored tree: the menu is not read for this
    await async_remove_menu_tree(hass, entry.entry_id)
    res = await _call(
        client, type=READ, entry_id=entry.entry_id, uris=[UNSELECTED_FLOAT]
    )
    assert res["error"]["code"] == "tree_unavailable"

    hass.data[DOMAIN].pop(entry.entry_id)
    res = await _call(
        client, type=READ, entry_id=entry.entry_id, uris=[UNSELECTED_FLOAT]
    )
    assert res["error"]["code"] == "not_loaded"

    assert aioclient_mock.call_count == 0
