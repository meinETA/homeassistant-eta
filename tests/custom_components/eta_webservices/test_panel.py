"""Tests for the sidebar panel."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices import (
    _apply_pending_rename,
    async_remove_entry,
    async_unload_entry,
)
from custom_components.eta_webservices.config_flow import EtaOptionsFlowHandler
from custom_components.eta_webservices.const import DOMAIN, STABLE_ID
from custom_components.eta_webservices.plant_card import panel
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.const import CONF_NAME


def _entry(**data):
    return MockConfigEntry(domain=DOMAIN, title="Keller", data=data)


def test_panel_url_uses_stable_id():
    """Sidebar url follows the frozen stable id."""
    assert panel.panel_url(_entry(**{STABLE_ID: "keller_haus"})) == "eta-keller-haus"
    assert panel.panel_url(_entry(host="192.168.0.5")) == "eta-192-168-0-5"


def test_sidebar_default_and_override(hass):
    """On by default, the stored choice wins."""
    hass.data[panel._DATA] = {}
    entry = _entry(**{STABLE_ID: "a"})
    assert panel.sidebar_enabled(hass, entry)
    hass.data[panel._DATA][entry.entry_id] = {"sidebar": False}
    assert not panel.sidebar_enabled(hass, entry)


def _setup_panel_data(hass):
    hass.data[panel._DATA] = {}
    hass.data[panel.CARD_JS_URL] = "/eta_webservices_static/eta-plant-card.js"


def test_update_keeps_panel_registered(hass):
    """Updating the panel never removes it, so the frontend stays on it."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    url = panel.panel_url(entry)

    with patch.object(frontend, "async_remove_panel") as remove:
        panel.async_update_panel(hass, entry)
        panel.async_update_panel(hass, entry)  # e.g. setup after a reload

    remove.assert_not_called()
    assert url in hass.data[frontend.DATA_PANELS]
    assert hass.data[frontend.DATA_PANELS][url].config["entry_id"] == entry.entry_id


def test_update_removes_disabled_panel(hass):
    """Switching the sidebar entry off removes the panel."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    panel.async_update_panel(hass, entry)

    hass.data[panel._DATA][entry.entry_id] = {"sidebar": False}
    panel.async_update_panel(hass, entry)

    assert panel.panel_url(entry) not in hass.data[frontend.DATA_PANELS]


@pytest.mark.parametrize(
    ("show_card", "get_url"), [(True, panel.panel_url), (False, panel.editor_url)]
)
async def test_rename_removes_old_panel(hass, show_card, get_url):
    """Reloading after an opt-in rename replaces the old sidebar URL."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "192_168_0_25"})
    entry.add_to_hass(hass)
    hass.data[DOMAIN] = {entry.entry_id: {}}
    hass.data[panel._DATA][entry.entry_id] = {"sidebar": show_card}
    panel.async_update_panel(hass, entry)
    old_url = get_url(entry)

    other = _entry(**{STABLE_ID: "other_plant"})
    panel.async_update_panel(hass, other)
    frontend.async_register_built_in_panel(
        hass,
        component_name="custom",
        frontend_url_path="unrelated",
        config={"entry_id": entry.entry_id, "_panel_custom": {"name": "other-panel"}},
    )

    flow = EtaOptionsFlowHandler()
    flow.hass = hass
    flow.handler = entry.entry_id
    flow.flow_id = "rename"
    flow.context = {}
    await flow.async_step_rename_entities({CONF_NAME: "Haus"})
    with patch.object(
        hass.config_entries, "async_unload_platforms", AsyncMock(return_value=True)
    ):
        assert await async_unload_entry(hass, entry)
    _apply_pending_rename(hass, entry)
    panel.async_update_panel(hass, entry)

    panels = hass.data[frontend.DATA_PANELS]
    assert old_url not in panels
    assert set(panels) == {get_url(entry), panel.panel_url(other), "unrelated"}


async def test_unload_keeps_panel_unless_disabled(hass):
    """A reload keeps the sidebar entry; disabling the entry removes it."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    entry.add_to_hass(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {}
    panel.async_update_panel(hass, entry)
    url = panel.panel_url(entry)
    unload_platforms = AsyncMock(return_value=True)

    with patch.object(hass.config_entries, "async_unload_platforms", unload_platforms):
        assert await async_unload_entry(hass, entry)
        assert url in hass.data[frontend.DATA_PANELS]

        hass.data[DOMAIN][entry.entry_id] = {}
        entry.disabled_by = ConfigEntryDisabler.USER
        assert await async_unload_entry(hass, entry)
        assert url not in hass.data[frontend.DATA_PANELS]


async def test_remove_entry_removes_panel(hass):
    """Deleting the entry removes its current panel and any old URLs."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    panel.async_update_panel(hass, entry)
    panels = hass.data[frontend.DATA_PANELS]
    for url in ("eta-old", "eta-old-entities"):
        frontend.async_register_built_in_panel(
            hass,
            component_name="custom",
            frontend_url_path=url,
            config=panels[panel.panel_url(entry)].config,
        )

    other = _entry(**{STABLE_ID: "other_plant"})
    panel.async_update_panel(hass, other)

    with (
        patch("custom_components.eta_webservices.async_remove_raw_data", AsyncMock()),
        patch("custom_components.eta_webservices.async_remove_menu_tree", AsyncMock()),
        patch(
            "custom_components.eta_webservices.async_remove_upload_info", AsyncMock()
        ),
    ):
        await async_remove_entry(hass, entry)

    assert set(panels) == {panel.panel_url(other)}


def test_editor_sidebar_entry(hass):
    """Editor with the card: list button in the card; without it: own admin-only entry."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    hass.data[panel.EDITOR_JS_URL] = "/eta_webservices_editor/eta-entity-editor.js"
    card_url = panel.panel_url(entry)
    url = panel.editor_url(entry)
    assert url == "eta-a-entities"
    assert panel.editor_sidebar_enabled(hass, entry)
    panels = hass.data.setdefault(frontend.DATA_PANELS, {})

    panel.async_update_panel(hass, entry)
    assert panels[card_url].config["editor_js_url"] is not None
    assert url not in panels

    hass.data[panel._DATA][entry.entry_id] = {"editor_sidebar": False}
    panel.async_update_panel(hass, entry)
    assert panels[card_url].config["editor_js_url"] is None
    assert url not in panels

    hass.data[panel._DATA][entry.entry_id] = {"sidebar": False, "editor_sidebar": True}
    panel.async_update_panel(hass, entry)
    assert card_url not in panels
    assert panels[url].require_admin
    assert panels[url].config["mode"] == "entities"

    hass.data[panel._DATA][entry.entry_id] = {"sidebar": False, "editor_sidebar": False}
    panel.async_update_panel(hass, entry)
    assert card_url not in panels
    assert url not in panels


def test_sidebar_preserves_tab_visibility(hass):
    """Changing sidebar options preserves user preferences."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    users = {"one": {"analytics": False}}
    hass.data[panel._DATA][entry.entry_id] = {"tab_visibility": users}
    with patch.object(panel, "async_update_panel"), patch.object(panel, "_save"):
        panel.async_set_sidebar(hass, entry, True, True)
    assert hass.data[panel._DATA][entry.entry_id] == {
        "sidebar": True,
        "editor_sidebar": True,
        "tab_visibility": users,
    }
