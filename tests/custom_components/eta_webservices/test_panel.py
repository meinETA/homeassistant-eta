"""Tests for the sidebar panel."""

from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices import (
    async_remove_entry,
    async_unload_entry,
    panel,
)
from custom_components.eta_webservices.const import DOMAIN, STABLE_ID
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryDisabler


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

    # the card's entry is never removed (only the unused editor entry)
    assert all(call.args[1] != url for call in remove.call_args_list)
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
    """Deleting the entry removes its sidebar entry."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    panel.async_update_panel(hass, entry)

    with (
        patch("custom_components.eta_webservices.async_remove_raw_data", AsyncMock()),
        patch("custom_components.eta_webservices.async_remove_menu_tree", AsyncMock()),
        patch(
            "custom_components.eta_webservices.async_remove_upload_info", AsyncMock()
        ),
    ):
        await async_remove_entry(hass, entry)

    assert panel.panel_url(entry) not in hass.data[frontend.DATA_PANELS]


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


def test_card_statistics_default_and_override(hass):
    """The statistics view is on by default; the sidebar step stores the choice."""
    _setup_panel_data(hass)
    entry = _entry(**{STABLE_ID: "a"})
    assert panel.card_statistics_enabled(hass, entry)
    with patch.object(panel, "async_update_panel"), patch.object(panel, "_save"):
        panel.async_set_sidebar(hass, entry, True, True, False)
    assert not panel.card_statistics_enabled(hass, entry)
    assert hass.data[panel._DATA][entry.entry_id] == {
        "sidebar": True,
        "editor_sidebar": True,
        "card_statistics": False,
    }
