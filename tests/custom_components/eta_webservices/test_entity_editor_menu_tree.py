"""Tests for the menu tree of the entity editor (data, API, migration)."""

import asyncio
import copy
from unittest.mock import AsyncMock, patch

from aiohttp import ClientSession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import xmltodict

from custom_components.eta_webservices import async_remove_entry
from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices.api import EtaAPI
from custom_components.eta_webservices.const import (
    DOMAIN,
    FLOAT_DICT,
    PENDING_DICT,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.entity_editor import menu_tree
from custom_components.eta_webservices.entity_editor.menu_tree import (
    async_ensure_menu_tree,
    async_load_menu_tree,
    async_save_menu_tree,
    prune_tree,
    stale_urls,
    stored_urls,
    tree_uris,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

DICT_NAMES = {
    "float_dict": FLOAT_DICT,
    "switches_dict": SWITCHES_DICT,
    "text_dict": TEXT_DICT,
    "writable_dict": WRITABLE_DICT,
    "pending_dict": PENDING_DICT,
}

SMALL_TREE = [
    {
        "uri": "/40/10021",
        "name": "Kessel",
        "children": [
            {"uri": "/40/10021/0/0/12000", "name": "Status"},
            {
                "uri": "/40/10021/0/0/10990",
                "name": "Eingänge",
                "children": [{"uri": "/40/10021/0/11109/0", "name": "Kessel"}],
            },
        ],
    }
]


def _walk(nodes):
    for node in nodes:
        yield node
        yield from _walk(node.get("children", []))


@pytest.fixture
def fixture_menu(load_fixture):
    """Return the parsed /user/menu of the endpoint fixture."""
    return xmltodict.parse(load_fixture("api_endpoint_data.json")["/user/menu"])


@pytest.fixture
def reference_config(load_fixture):
    """Return the v1.2 reference discovery result as config dicts."""
    reference = load_fixture("api_assignment_reference_values_v12.json")
    return {key: reference[name] for name, key in DICT_NAMES.items()}


# ---------------------------------------------------------------------------
# build_menu_tree
# ---------------------------------------------------------------------------


def test_build_menu_tree_from_fixture(fixture_menu):
    """All fubs in menu order, every node of the menu, duplicates kept."""
    tree = APIClient.build_menu_tree(fixture_menu)

    assert [fub["name"] for fub in tree] == [
        "LagerUm.",
        "HK",
        "Fbh",
        "Sys",
        "Kessel",
        "WW",
    ]
    assert tree[0]["uri"] == "/40/10211"
    nodes = list(_walk(tree))
    assert len(nodes) == 698
    # the same URI under several parents is kept at every place
    assert len({node["uri"] for node in nodes}) < len(nodes)
    # every URI of the menu is in the tree
    client = APIClient(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    assert tree_uris(tree) == set(client.extract_uris(fixture_menu))


def test_build_menu_tree_single_child_and_leaves(fixture_menu):
    """A single child is a list too; leaves have no children key."""
    tree = APIClient.build_menu_tree(fixture_menu)
    outputs = next(c for c in tree[0]["children"] if c["name"] == "Ausgänge")

    assert isinstance(outputs["children"], list)
    assert len(outputs["children"]) == 1
    leaf = tree[0]["children"][0]
    assert leaf == {"uri": "/40/10211/0/0/13986", "name": "Typ der Umschalteinheit"}


def test_build_menu_tree_single_fub_and_empty_menu():
    """A menu with one fub (dict instead of list) and an empty menu work."""
    single = xmltodict.parse(
        '<eta><menu uri="/user/menu"><fub uri="/1" name="A">'
        '<object uri="/1/1" name="B"/></fub></menu></eta>'
    )
    assert APIClient.build_menu_tree(single) == [
        {"uri": "/1", "name": "A", "children": [{"uri": "/1/1", "name": "B"}]}
    ]
    empty = xmltodict.parse('<eta><menu uri="/user/menu"/></eta>')
    assert APIClient.build_menu_tree(empty) == []


# ---------------------------------------------------------------------------
# get_all_sensors / get_menu_tree
# ---------------------------------------------------------------------------


def _fixture_api(load_fixture, is_v12: bool) -> EtaAPI:
    endpoint_data = load_fixture("api_endpoint_data.json")
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=is_v12)

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(
            return_value=endpoint_data.get(
                suffix,
                '<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>',
            )
        )
        return response

    api._http.get_request = mock_get_request
    return api


@pytest.mark.parametrize("is_v12", [True, False])
async def test_get_all_sensors_fills_menu_tree(load_fixture, fixture_menu, is_v12):
    """Both discovery routes return the tree of the menu they read."""
    api = _fixture_api(load_fixture, is_v12)
    tree = []

    await api.get_all_sensors(False, {}, {}, {}, {}, {}, menu_tree=tree)

    assert tree == APIClient.build_menu_tree(fixture_menu)


async def test_get_menu_tree(load_fixture, fixture_menu):
    """get_menu_tree reads the menu once and returns its tree."""
    api = _fixture_api(load_fixture, True)

    assert await api.get_menu_tree() == APIClient.build_menu_tree(fixture_menu)


# ---------------------------------------------------------------------------
# stale_urls / prune_tree
# ---------------------------------------------------------------------------


def test_reference_data_fits_fixture_tree(fixture_menu, reference_config):
    """Right after a discovery, every stored URL is in the tree."""
    tree = APIClient.build_menu_tree(fixture_menu)

    assert len(stored_urls(reference_config)) == 485
    assert stale_urls(tree, reference_config) == set()


def test_removed_fub_makes_data_stale(fixture_menu, reference_config):
    """URLs of nodes that are gone from the menu are reported."""
    tree = APIClient.build_menu_tree(fixture_menu)
    hot_water = next(fub for fub in tree if fub["name"] == "WW")
    tree.remove(hot_water)

    stale = stale_urls(tree, reference_config)

    assert stale
    assert all(url.startswith("/120/10111/") for url in stale)


def test_stored_urls_skips_old_data_types():
    """Leftovers of old config versions (lists, missing dicts) are ignored."""
    config = {
        FLOAT_DICT: {"a": {"url": "/1"}},
        WRITABLE_DICT: ["eta_old"],
        TEXT_DICT: {"b": "not a dict", "c": {"url": ""}},
    }
    assert stored_urls(config) == {"/1"}


def test_prune_tree_keeps_only_paths_to_urls():
    """Groups without any of the URLs disappear; the input stays unchanged."""
    original = copy.deepcopy(SMALL_TREE)

    pruned = prune_tree(SMALL_TREE, {"/40/10021/0/0/12000"})

    assert pruned == [
        {
            "uri": "/40/10021",
            "name": "Kessel",
            "children": [{"uri": "/40/10021/0/0/12000", "name": "Status"}],
        }
    ]
    assert original == SMALL_TREE
    assert prune_tree(SMALL_TREE, set()) == []


def test_prune_tree_keeps_group_that_is_a_value():
    """A node that is a value and a group stays when only its own URL is kept."""
    pruned = prune_tree(SMALL_TREE, {"/40/10021/0/0/10990"})

    group = pruned[0]["children"][0]
    assert group == {"uri": "/40/10021/0/0/10990", "name": "Eingänge"}


# ---------------------------------------------------------------------------
# store + migration
# ---------------------------------------------------------------------------


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={CONF_HOST: "1.2.3.4", CONF_PORT: 8080}
    )
    entry.add_to_hass(hass)
    return entry


def _config(entry: MockConfigEntry) -> dict:
    return {**entry.data, REQUEST_SEMAPHORE: asyncio.Semaphore(1)}


async def test_save_and_load_menu_tree(hass: HomeAssistant):
    """The store keeps the tree, the build time and the discovery time."""
    await async_save_menu_tree(hass, "e1", SMALL_TREE, last_discovery="2026-01-01")

    data = await async_load_menu_tree(hass, "e1")

    assert data["tree"] == SMALL_TREE
    assert data["last_discovery"] == "2026-01-01"
    assert data["built_at"]
    assert await async_load_menu_tree(hass, "other") is None


async def test_ensure_menu_tree_builds_missing_tree(hass: HomeAssistant):
    """Without a stored tree, the menu is read once and stored without discovery time."""
    entry = _entry(hass)

    with (
        patch.object(EtaAPI, "get_menu_tree", AsyncMock(return_value=SMALL_TREE)),
        patch.object(hass.config_entries, "async_update_entry") as update_entry,
    ):
        await async_ensure_menu_tree(hass, entry, _config(entry))

    data = await async_load_menu_tree(hass, entry.entry_id)
    assert data["tree"] == SMALL_TREE
    assert data["last_discovery"] is None
    # never touches the config entry, so the integration is not reloaded
    update_entry.assert_not_called()


async def test_ensure_menu_tree_keeps_existing_tree(hass: HomeAssistant):
    """An existing tree is not read again."""
    entry = _entry(hass)
    await async_save_menu_tree(hass, entry.entry_id, SMALL_TREE, "2026-01-01")

    with patch.object(EtaAPI, "get_menu_tree", AsyncMock()) as get_menu_tree:
        await async_ensure_menu_tree(hass, entry, _config(entry))

    get_menu_tree.assert_not_called()
    data = await async_load_menu_tree(hass, entry.entry_id)
    assert data["last_discovery"] == "2026-01-01"


@pytest.mark.parametrize("result", [OSError("offline"), []])
async def test_ensure_menu_tree_stores_nothing_on_failure(hass: HomeAssistant, result):
    """A terminal error or an empty menu stores nothing, so the next setup retries."""
    entry = _entry(hass)
    mock = (
        AsyncMock(side_effect=result)
        if isinstance(result, Exception)
        else AsyncMock(return_value=result)
    )

    with patch.object(EtaAPI, "get_menu_tree", mock):
        await async_ensure_menu_tree(hass, entry, _config(entry))

    assert await async_load_menu_tree(hass, entry.entry_id) is None


async def test_remove_entry_deletes_menu_tree(hass: HomeAssistant):
    """Deleting the config entry deletes its tree."""
    entry = _entry(hass)
    await async_save_menu_tree(hass, entry.entry_id, SMALL_TREE, None)

    with (
        patch("custom_components.eta_webservices.async_forget_entry"),
        patch("custom_components.eta_webservices.async_remove_raw_data", AsyncMock()),
        patch(
            "custom_components.eta_webservices.async_remove_upload_info", AsyncMock()
        ),
    ):
        await async_remove_entry(hass, entry)

    assert await async_load_menu_tree(hass, entry.entry_id) is None


def test_store_key_is_per_entry(hass: HomeAssistant):
    """Each entry has its own store file."""
    assert menu_tree._store(hass, "abc").key == f"{DOMAIN}.menu_tree_abc"
