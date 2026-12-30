"""Exercise tab management through both admin entry points and a live viewer."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser

from custom_components.eta_webservices.const import DOMAIN, PANEL_DATA, STABLE_ID
from custom_components.eta_webservices.plant_card import card, panel
from custom_components.eta_webservices.plant_card.tab_visibility import (
    async_user_settings,
    visible_tabs,
)
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.components import websocket_api
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.storage import Store

COMMAND = f"{DOMAIN}/tab_visibility"


@pytest.fixture
async def plant(hass):
    """Register a plant and its WebSocket commands."""
    entry = MockConfigEntry(
        domain=DOMAIN, data={STABLE_ID: "boiler"}, options={"kept": 1}
    )
    entry.add_to_hass(hass)
    hass.data[DOMAIN] = {entry.entry_id: {}}
    await panel.async_setup_panels(hass)
    websocket_api.async_register_command(hass, card.ws_topology)
    return entry.entry_id


async def _call(client, command, **data):
    await client.send_json_auto_id({"type": command, **data})
    return await client.receive_json()


async def test_migration(hass, hass_admin_user, hass_read_only_user, hass_owner_user):
    """Apply the legacy switch once, including owners, preserving existing choices."""
    system = MockUser(system_generated=True).add_to_hass(hass)
    store = Store(hass, 1, f"{DOMAIN}.panel")
    await store.async_save(
        {
            "off": {"card_statistics": False, "card": {"title": "Boiler"}},
            "on": {"card_statistics": True},
            "mixed": {
                "card_statistics": False,
                "tab_visibility": {hass_admin_user.id: {"analytics": True}},
            },
        }
    )
    await panel.async_setup_panels(hass)
    saved = await store.async_load()
    assert saved == hass.data[PANEL_DATA]
    assert saved["off"]["card"] == {"title": "Boiler"}
    assert all("card_statistics" not in data for data in saved.values())
    assert system.id not in saved["off"]["tab_visibility"]
    for user in (hass_admin_user, hass_read_only_user, hass_owner_user):
        assert not visible_tabs(hass, "off", user)["analytics"]
        assert visible_tabs(hass, "on", user)["analytics"]
    assert visible_tabs(hass, "mixed", hass_admin_user)["analytics"]
    # A subsequent load must not apply the migration to newer users.
    added = MockUser().add_to_hass(hass)
    with patch.object(websocket_api, "async_register_command"):
        await panel.async_setup_panels(hass)
    assert visible_tabs(hass, "off", added)["analytics"]


async def test_admin_and_viewer(
    hass,
    plant,
    hass_ws_client,
    hass_admin_user,
    hass_read_only_user,
    hass_read_only_access_token,
):
    """Only admins see the account list. Users receive their own updates."""
    admin = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, hass_read_only_access_token)
    uid = hass_read_only_user.id
    other = MockConfigEntry(domain=DOMAIN, data={STABLE_ID: "other"})
    other.add_to_hass(hass)
    default = {"control": False, "analytics": True}
    for command, data in [
        ("get", {}),
        ("save", {"revision": "old", "control": [], "analytics": []}),
    ]:
        reply = await _call(viewer, f"{COMMAND}/{command}", entry_id=plant, **data)
        assert reply["error"]["code"] == "unauthorized"
    sub = await _call(viewer, f"{COMMAND}/subscribe", entry_id=plant)
    assert sub["success"]
    assert (await viewer.receive_json())["event"] == default
    current = (await _call(admin, f"{COMMAND}/get", entry_id=plant))["result"]
    rows = {user["id"]: user for user in current["users"]}
    assert rows[hass_admin_user.id]["control"]
    assert not rows[uid]["control"]
    assert rows[uid]["analytics"]
    save = {
        "entry_id": plant,
        "revision": current["revision"],
        "control": [uid],
        "analytics": [],
    }
    assert (await _call(admin, f"{COMMAND}/save", **save))["success"]
    assert (await viewer.receive_json())["event"] == {
        "control": True,
        "analytics": False,
    }
    assert visible_tabs(hass, plant, hass_admin_user) == {
        "control": False,
        "analytics": False,
    }
    topology = (await _call(viewer, f"{DOMAIN}/topology"))["result"]
    plants = {p["entry_id"]: p for p in topology}
    assert plants[plant]["tab_visibility"] == {"control": True, "analytics": False}
    assert not plants[plant]["statistics"]
    assert plants[other.entry_id]["tab_visibility"] == default
    assert uid not in str(topology)
    assert (await _call(viewer, f"{DOMAIN}/panel_config", entry_id=plant))[
        "result"
    ] == {}
    assert (await _call(viewer, "unsubscribe_events", subscription=sub["id"]))[
        "success"
    ]
    stale = await _call(admin, f"{COMMAND}/save", **save)
    assert stale["error"]["code"] == "visibility_changed"
    assert visible_tabs(hass, plant, hass_read_only_user)["control"]


async def test_validation(hass, plant, hass_ws_client):
    """Reject unknown users, plants and settings, including attempts to hide Plant."""
    admin = await hass_ws_client(hass)
    current = await async_user_settings(hass, plant)
    save = {
        "entry_id": plant,
        "revision": current["revision"],
        "control": [],
        "analytics": [],
    }
    for extra, code in [
        ({"entry_id": "missing"}, "not_found"),
        ({"control": ["missing"]}, "invalid_user"),
        ({"reset": ["missing"]}, "invalid_user"),
        ({"analytics": False}, "invalid_format"),
        ({"plant": []}, "invalid_format"),
    ]:
        reply = await _call(admin, f"{COMMAND}/save", **{**save, **extra})
        assert reply["error"]["code"] == code
    assert plant not in hass.data[PANEL_DATA]


async def test_role_changes_and_reset(
    hass, plant, hass_ws_client, hass_read_only_user, hass_read_only_access_token
):
    """Role defaults are live and a reset clears even an exception matching the role."""
    admin = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, hass_read_only_access_token)
    user = hass_read_only_user
    await _call(viewer, f"{COMMAND}/subscribe", entry_id=plant)
    assert not (await viewer.receive_json())["event"]["control"]
    await hass.auth.async_update_user(user, group_ids=[GROUP_ID_ADMIN])
    assert (await viewer.receive_json())["event"]["control"]
    await hass.auth.async_update_user(user, group_ids=[])
    assert not (await viewer.receive_json())["event"]["control"]

    async def save_all(reset):
        current = await async_user_settings(hass, plant)
        ids = [row["id"] for row in current["users"]]
        result = await _call(
            admin,
            f"{COMMAND}/save",
            entry_id=plant,
            revision=current["revision"],
            control=ids,
            analytics=ids,
            reset=reset,
        )
        assert result["success"]

    await save_all([])
    assert (await viewer.receive_json())["event"]["control"]
    await hass.auth.async_update_user(user, group_ids=[GROUP_ID_ADMIN], name="Renamed")
    await save_all([])
    assert hass.data[PANEL_DATA][plant]["tab_visibility"][user.id] == {"control": True}
    await save_all([user.id])
    await hass.auth.async_update_user(user, group_ids=[])
    assert not (await viewer.receive_json())["event"]["control"]
    await save_all([])
    assert (await viewer.receive_json())["event"]["control"]
    await viewer.close()
    await hass.auth.async_remove_user(user)
    await hass.async_block_till_done()
    assert user.id not in hass.data[PANEL_DATA][plant]["tab_visibility"]


async def test_options_shared_with_sidebar(
    hass, enable_custom_integrations, plant, hass_ws_client, hass_admin_user
):
    """Open the two checklists, detect another editor, then clear both lists."""
    admin = await hass_ws_client(hass)
    one = MockUser(name="Tablet").add_to_hass(hass)
    two = MockUser(name="Tablet").add_to_hass(hass)
    system = MockUser(system_generated=True).add_to_hass(hass)
    with patch("homeassistant.config_entries.async_process_deps_reqs", AsyncMock()):
        menu = await hass.config_entries.options.async_init(plant)
    configure = hass.config_entries.options.async_configure
    form = await configure(menu["flow_id"], {"next_step_id": "user_management"})
    fields = form["data_schema"].schema
    selected = {str(k): set(k.description["suggested_value"]) for k in fields}
    assert hass_admin_user.id in selected["control"]
    assert one.id not in selected["control"]
    assert {one.id, two.id} <= selected["analytics"]
    choices = {o["value"]: o["label"] for o in fields["control"].config["options"]}
    assert choices[one.id] != choices[two.id]
    assert system.id not in choices
    current = await async_user_settings(hass, plant)
    result = await _call(
        admin,
        f"{COMMAND}/save",
        entry_id=plant,
        revision=current["revision"],
        control=[one.id],
        analytics=[two.id],
    )
    assert result["success"]
    conflict = await configure(menu["flow_id"], {"control": [], "analytics": []})
    assert conflict["errors"] == {"base": "visibility_changed"}
    assert visible_tabs(hass, plant, one)["control"]
    result = await configure(menu["flow_id"], {})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {"kept": 1}
    saved = (await _call(admin, f"{COMMAND}/get", entry_id=plant))["result"]
    assert all(not user["control"] and not user["analytics"] for user in saved["users"])
