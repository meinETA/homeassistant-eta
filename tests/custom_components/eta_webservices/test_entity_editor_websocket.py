"""Tests for the websocket commands and tree payload of the entity editor."""

import asyncio
import copy
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import xmltodict

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices.api import EtaAPI
from custom_components.eta_webservices.const import (
    BACKGROUND_DISCOVERY,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    DOMAIN,
    FLOAT_DICT,
    PENDING_DICT,
    PRESET_ALL,
    PRESET_NONE,
    PRESET_RECOMMENDED,
    READ_ONLY,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.entity_editor.menu_tree import (
    async_remove_menu_tree,
    async_save_menu_tree,
    tree_uris,
)
from custom_components.eta_webservices.entity_editor.selection import (
    clean_selection,
    editor_payload,
    preset_selection,
)
from custom_components.eta_webservices.entity_editor.websocket import (
    async_register_commands,
)
from custom_components.eta_webservices.topology import is_role_uri
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

DICT_NAMES = {
    "float_dict": FLOAT_DICT,
    "switches_dict": SWITCHES_DICT,
    "text_dict": TEXT_DICT,
    "writable_dict": WRITABLE_DICT,
    "pending_dict": PENDING_DICT,
}
CHOSEN = (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CHOSEN_PENDING_SENSORS,
)


def _walk(nodes):
    for node in nodes:
        yield node
        yield from _walk(node.get("children", []))


@pytest.fixture
def fixture_tree(load_fixture):
    """Return the menu tree of the endpoint fixture."""
    menu = xmltodict.parse(load_fixture("api_endpoint_data.json")["/user/menu"])
    return APIClient.build_menu_tree(menu)


@pytest.fixture
def reference_config(load_fixture):
    """Return the v1.2 reference discovery result as entry data, a few chosen."""
    reference = load_fixture("api_assignment_reference_values_v12.json")
    config = {key: reference[name] for name, key in DICT_NAMES.items()}
    config[CHOSEN_FLOAT_SENSORS] = list(config[FLOAT_DICT])[:3]
    config[CHOSEN_SWITCHES] = list(config[SWITCHES_DICT])[:2]
    config[CHOSEN_TEXT_SENSORS] = []
    config[CHOSEN_WRITABLE_SENSORS] = list(config[WRITABLE_DICT])[:2]
    config[CHOSEN_PENDING_SENSORS] = []
    return config


# ---------------------------------------------------------------------------
# payload
# ---------------------------------------------------------------------------


def test_payload_from_fixture(fixture_tree, reference_config):
    """Every stored value is one tree node with all its entity variants."""
    payload = editor_payload(fixture_tree, reference_config)
    nodes = list(_walk(payload["tree"]))
    eps = {node["uri"]: node["ep"] for node in nodes if "ep" in node}

    assert len(eps) == 485
    for kind, dict_key in (
        ("sensor", FLOAT_DICT),
        ("switch", SWITCHES_DICT),
        ("text", TEXT_DICT),
        ("number", WRITABLE_DICT),
        ("pending", PENDING_DICT),
    ):
        ids = {ep["ids"][kind] for ep in eps.values() if kind in ep["kinds"]}
        assert ids == set(reference_config[dict_key])
    # sensor and number entity of one value share a node
    assert any(ep["kinds"] == ["sensor", "number"] for ep in eps.values())
    # switches the terminal does not let write are binary sensors already
    binary = [ep for ep in eps.values() if ep.get("binary")]
    assert len(binary) == sum(
        1 for e in reference_config[SWITCHES_DICT].values() if not e["is_writable"]
    )
    # no units without meaning, whole numbers without ".0"
    assert not {ep["unit"] for ep in eps.values()} & {"unitless", "timeslot"}
    assert not any(
        isinstance(ep["value"], float) and ep["value"].is_integer()
        for ep in eps.values()
    )
    # only stored values and the groups leading to them
    assert all("ep" in node or node.get("children") for node in nodes)
    assert len(nodes) < len(list(_walk(fixture_tree)))
    assert payload["stale_count"] == 0
    assert payload["read_only"] is False
    assert (
        payload["selection"][CHOSEN_FLOAT_SENSORS]
        == (reference_config[CHOSEN_FLOAT_SENSORS])
    )


def test_payload_recommended(fixture_tree, reference_config):
    """Recommended values provide card roles and are part of the tree."""
    payload = editor_payload(fixture_tree, reference_config)
    uris = tree_uris(payload["tree"])

    assert len(payload["recommended"]) > 20
    assert all(uri in uris and is_role_uri(uri) for uri in payload["recommended"])


def test_payload_stale_when_menu_changed(fixture_tree, reference_config):
    """Stored values missing in the menu are counted and not shown."""
    tree = [fub for fub in fixture_tree if fub["name"] != "WW"]

    payload = editor_payload(tree, reference_config)

    assert payload["stale_count"] > 0
    assert all(fub["name"] != "WW" for fub in payload["tree"])


def test_clean_selection(reference_config):
    """Unknown ids go, duplicates across categories go, read-only drops writable."""
    float_id = next(iter(reference_config[FLOAT_DICT]))
    writable_id = next(iter(reference_config[WRITABLE_DICT]))
    selection = {
        CHOSEN_FLOAT_SENSORS: [float_id, "eta_unknown"],
        CHOSEN_TEXT_SENSORS: [float_id],  # not a text id
        CHOSEN_WRITABLE_SENSORS: [writable_id],
    }

    cleaned = clean_selection(reference_config, selection, read_only=False)
    assert cleaned == {
        CHOSEN_FLOAT_SENSORS: [float_id],
        CHOSEN_SWITCHES: [],
        CHOSEN_TEXT_SENSORS: [],
        CHOSEN_WRITABLE_SENSORS: [writable_id],
        CHOSEN_PENDING_SENSORS: [],
    }
    read_only = clean_selection(reference_config, selection, read_only=True)
    assert read_only[CHOSEN_WRITABLE_SENSORS] == []


def test_preset_selection(reference_config):
    """All, recommended and none on the reference plant."""
    every = preset_selection(reference_config, PRESET_ALL, read_only=False)
    for dict_key, chosen_key in (
        (FLOAT_DICT, CHOSEN_FLOAT_SENSORS),
        (TEXT_DICT, CHOSEN_TEXT_SENSORS),
        (WRITABLE_DICT, CHOSEN_WRITABLE_SENSORS),
    ):
        assert every[chosen_key] == list(reference_config[dict_key])

    none = preset_selection(reference_config, PRESET_NONE, read_only=False)
    assert all(ids == [] for ids in none.values())

    recommended = preset_selection(
        reference_config, PRESET_RECOMMENDED, read_only=False
    )
    url_of = {
        uid: endpoint["url"]
        for key in (FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT, PENDING_DICT)
        for uid, endpoint in reference_config[key].items()
    }
    chosen = [uid for ids in recommended.values() for uid in ids]
    assert chosen
    assert all(is_role_uri(url_of[uid]) for uid in chosen)
    # sensor and number variant of the same value together
    writable_urls = {url_of[uid] for uid in recommended[CHOSEN_WRITABLE_SENSORS]}
    float_urls = {url_of[uid] for uid in recommended[CHOSEN_FLOAT_SENSORS]}
    assert writable_urls & float_urls
    assert len({url_of[uid] for uid in chosen}) > 20


def test_preset_selection_read_only(reference_config):
    """Read-only mode drops the writable entities of every preset."""
    for preset in (PRESET_ALL, PRESET_RECOMMENDED):
        chosen = preset_selection(reference_config, preset, read_only=True)
        assert chosen[CHOSEN_WRITABLE_SENSORS] == []
        assert chosen[CHOSEN_FLOAT_SENSORS]


def test_clean_selection_sanitizes_duplicates():
    """An id chosen as float sensor and switch stays a float sensor only."""
    config = {
        FLOAT_DICT: {"a": {"url": "/1"}},
        SWITCHES_DICT: {"a": {"url": "/1"}},
    }

    cleaned = clean_selection(
        config, {CHOSEN_FLOAT_SENSORS: ["a"], CHOSEN_SWITCHES: ["a"]}, False
    )

    assert cleaned[CHOSEN_FLOAT_SENSORS] == ["a"]
    assert cleaned[CHOSEN_SWITCHES] == []


# ---------------------------------------------------------------------------
# websocket commands
# ---------------------------------------------------------------------------


@pytest.fixture
async def entry(hass: HomeAssistant, reference_config, fixture_tree):
    """A loaded entry with the reference data and a stored tree."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={CONF_HOST: "1.2.3.4", CONF_PORT: 8080, **reference_config},
        options={UPDATE_INTERVAL: 60},
    )
    entry.add_to_hass(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        **entry.data,
        REQUEST_SEMAPHORE: asyncio.Semaphore(1),
    }
    await async_save_menu_tree(
        hass, entry.entry_id, fixture_tree, "2026-12-01T10:00:00+00:00"
    )
    async_register_commands(hass)
    return entry


async def _call(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_ws_entity_tree(hass: HomeAssistant, hass_ws_client, entry):
    """The tree command returns the payload and the time of the last discovery."""
    client = await hass_ws_client(hass)

    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)

    assert res["success"], res
    result = res["result"]
    assert result["last_discovery"] == "2026-12-01T10:00:00+00:00"
    assert result["stale_count"] == 0
    assert set(result["selection"]) == set(CHOSEN)
    assert result["tree"]
    assert result["recommended"]


async def test_ws_entity_tree_builds_missing_tree(
    hass: HomeAssistant, hass_ws_client, entry, fixture_tree
):
    """Without a stored tree, the menu is read now."""
    await async_remove_menu_tree(hass, entry.entry_id)
    client = await hass_ws_client(hass)

    with patch.object(
        EtaAPI, "get_menu_tree", AsyncMock(return_value=fixture_tree)
    ) as get_menu_tree:
        res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)

    get_menu_tree.assert_awaited_once()
    assert res["success"], res
    assert res["result"]["last_discovery"] is None


async def test_ws_entity_tree_unavailable(hass: HomeAssistant, hass_ws_client, entry):
    """A terminal that does not answer gives tree_unavailable."""
    await async_remove_menu_tree(hass, entry.entry_id)
    client = await hass_ws_client(hass)

    with patch.object(
        EtaAPI, "get_menu_tree", AsyncMock(side_effect=OSError("offline"))
    ):
        res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)

    assert not res["success"]
    assert res["error"]["code"] == "tree_unavailable"


async def test_ws_entry_errors(hass: HomeAssistant, hass_ws_client, entry):
    """Unknown, unloaded and still discovering entries give their error codes."""
    client = await hass_ws_client(hass)

    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id="nope")
    assert res["error"]["code"] == "not_found"

    other = MockConfigEntry(domain="other_domain")
    other.add_to_hass(hass)
    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=other.entry_id)
    assert res["error"]["code"] == "not_found"

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, BACKGROUND_DISCOVERY: True}
    )
    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)
    assert res["error"]["code"] == "discovery_running"

    hass.data[DOMAIN].pop(entry.entry_id)
    res = await _call(
        client,
        type=f"{DOMAIN}/entity_selection/save",
        entry_id=entry.entry_id,
        selection={},
        read_only=False,
    )
    assert res["error"]["code"] == "not_loaded"


async def test_ws_admin_only(
    hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, entry
):
    """Users without admin rights can use neither command."""
    client = await hass_ws_client(hass, hass_read_only_access_token)

    res = await _call(client, type=f"{DOMAIN}/entity_tree", entry_id=entry.entry_id)
    assert res["error"]["code"] == "unauthorized"
    res = await _call(
        client,
        type=f"{DOMAIN}/entity_selection/save",
        entry_id=entry.entry_id,
        selection={},
        read_only=False,
    )
    assert res["error"]["code"] == "unauthorized"


async def test_ws_save_selection(
    hass: HomeAssistant, hass_ws_client, entry, reference_config
):
    """Saving stores the cleaned lists in the options and removes deselected entities."""
    registry = er.async_get(hass)
    float_ids = reference_config[CHOSEN_FLOAT_SENSORS]
    kept = registry.async_get_or_create(
        "sensor", DOMAIN, float_ids[0], config_entry=entry
    )
    dropped = registry.async_get_or_create(
        "sensor", DOMAIN, float_ids[1], config_entry=entry
    )
    writable = registry.async_get_or_create(
        "number",
        DOMAIN,
        reference_config[CHOSEN_WRITABLE_SENSORS][0],
        config_entry=entry,
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"rename_reselect_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="rename_reselect",
    )
    client = await hass_ws_client(hass)

    res = await _call(
        client,
        type=f"{DOMAIN}/entity_selection/save",
        entry_id=entry.entry_id,
        selection={
            CHOSEN_FLOAT_SENSORS: [float_ids[0], "eta_unknown"],
            CHOSEN_SWITCHES: reference_config[CHOSEN_SWITCHES],
            CHOSEN_WRITABLE_SENSORS: reference_config[CHOSEN_WRITABLE_SENSORS],
        },
        read_only=True,
    )

    assert res["success"], res
    assert res["result"] == {"changed": True}
    assert entry.options[UPDATE_INTERVAL] == 60  # other options are kept
    assert entry.options[CHOSEN_FLOAT_SENSORS] == [float_ids[0]]
    assert entry.options[CHOSEN_SWITCHES] == reference_config[CHOSEN_SWITCHES]
    assert entry.options[CHOSEN_WRITABLE_SENSORS] == []  # read-only mode
    assert entry.options[CHOSEN_TEXT_SENSORS] == []
    assert entry.options[READ_ONLY] is True
    assert registry.async_get(kept.entity_id) is not None
    assert registry.async_get(dropped.entity_id) is None
    assert registry.async_get(writable.entity_id) is None
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, f"rename_reselect_{entry.entry_id}")
        is None
    )


async def test_ws_save_unchanged(
    hass: HomeAssistant, hass_ws_client, entry, reference_config
):
    """Saving the same selection changes nothing, so the entry is not reloaded."""
    client = await hass_ws_client(hass)
    options = copy.deepcopy(dict(entry.options))

    with patch.object(hass.config_entries, "async_update_entry") as update_entry:
        res = await _call(
            client,
            type=f"{DOMAIN}/entity_selection/save",
            entry_id=entry.entry_id,
            selection={key: reference_config[key] for key in CHOSEN},
            read_only=False,
        )

    assert res["result"] == {"changed": False}
    update_entry.assert_not_called()
    assert dict(entry.options) == options


async def test_ws_save_read_only_off_is_stored(
    hass: HomeAssistant, hass_ws_client, entry, reference_config
):
    """Turning read-only mode off stores an explicit False."""
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, READ_ONLY: True}
    )
    client = await hass_ws_client(hass)

    res = await _call(
        client,
        type=f"{DOMAIN}/entity_selection/save",
        entry_id=entry.entry_id,
        selection={key: reference_config[key] for key in CHOSEN},
        read_only=False,
    )

    assert res["result"] == {"changed": True}
    assert entry.options[READ_ONLY] is False


async def test_ws_save_read_only_off_overrides_entry_data(
    hass: HomeAssistant, hass_ws_client, entry, reference_config
):
    """After a rename the flag sits in entry.data; the options still turn it off."""
    hass.config_entries.async_update_entry(entry, data={**entry.data, READ_ONLY: True})
    client = await hass_ws_client(hass)

    res = await _call(
        client,
        type=f"{DOMAIN}/entity_selection/save",
        entry_id=entry.entry_id,
        selection={key: reference_config[key] for key in CHOSEN},
        read_only=False,
    )

    assert res["result"] == {"changed": True}
    assert {**entry.data, **entry.options}[READ_ONLY] is False
