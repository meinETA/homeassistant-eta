"""Optional sidebar entries per plant: the plant card full screen and the entity editor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .card import CARD_JS_URL
from .const import DOMAIN, PANEL_DATA, SIDEBAR_PANEL, STABLE_ID
from .entity_editor.websocket import EDITOR_JS_URL

_STORE = f"{DOMAIN}_panel_store"
_PANEL_NAME = "eta-plant-panel"
# name of the editor's sidebar entry after the plant name
_EDITOR_TITLE = {"de": "Entitäten", "en": "Entities", "it": "Entità"}
_DATA = PANEL_DATA


async def async_setup_panels(hass: HomeAssistant) -> None:
    """Load the panel settings and register the websocket commands."""
    store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.panel")
    hass.data[_STORE] = store
    hass.data[_DATA] = await store.async_load() or {}
    websocket_api.async_register_command(hass, ws_panel_get)
    websocket_api.async_register_command(hass, ws_panel_save)


def panel_url(entry: ConfigEntry) -> str:
    """Return the sidebar url of an entry, based on its frozen stable id."""
    stable = entry.data.get(STABLE_ID) or str(entry.data.get(CONF_HOST, ""))
    return "eta-" + "".join(c if c.isalnum() else "-" for c in stable.lower())


def editor_url(entry: ConfigEntry) -> str:
    """Return the sidebar url of the entity editor of an entry."""
    return f"{panel_url(entry)}-entities"


def sidebar_enabled(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether the entry shows the plant card in the sidebar."""
    stored = hass.data[_DATA].get(entry.entry_id, {})
    return stored.get("sidebar", bool(entry.data.get(SIDEBAR_PANEL, True)))


def editor_sidebar_enabled(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether the entry shows the entity editor in the sidebar."""
    return bool(hass.data[_DATA].get(entry.entry_id, {}).get("editor_sidebar", True))


def card_statistics_enabled(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether the plant card shows the statistics (energy signature)."""
    return bool(hass.data[_DATA].get(entry.entry_id, {}).get("card_statistics", True))


def _save(hass: HomeAssistant) -> None:
    hass.data[_STORE].async_delay_save(lambda: hass.data[_DATA], 1)


@callback
def async_set_sidebar(
    hass: HomeAssistant,
    entry: ConfigEntry,
    enabled: bool,
    editor: bool = True,
    statistics: bool = True,
) -> None:
    """Store the sidebar settings and apply them right away."""
    stored = hass.data[_DATA].setdefault(entry.entry_id, {})
    stored["sidebar"] = enabled
    stored["editor_sidebar"] = editor
    stored["card_statistics"] = statistics
    _save(hass)
    async_update_panel(hass, entry)


@callback
def _async_remove_entry_panels(
    hass: HomeAssistant, entry_id: str, *, keep_url: str | None = None
) -> None:
    """Remove ETA panels owned by the entry, including URLs from before a rename."""
    panels = hass.data.get(frontend.DATA_PANELS, {})
    for url, registered_panel in list(panels.items()):
        config = registered_panel.config or {}
        custom = config.get("_panel_custom")
        if (
            url != keep_url
            and config.get("entry_id") == entry_id
            and isinstance(custom, dict)
            and custom.get("name") == _PANEL_NAME
        ):
            frontend.async_remove_panel(hass, url, warn_if_unknown=False)


@callback
def async_update_panel(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Register, update or remove the sidebar entries of a config entry.

    Plant card on: one entry with the card, the entity editor opens from its
    list button (only with the editor on). Plant card off and editor on: the
    editor alone as its own entry (admins only).

    Update the panel in place when its URL stays the same so the frontend
    stays on it.
    """
    # the plant name set via the gear wins over the entry title
    title = hass.data[_DATA].get(entry.entry_id, {}).get("card", {}).get("title")
    title = title or entry.title
    card = sidebar_enabled(hass, entry)
    editor = editor_sidebar_enabled(hass, entry)
    config = {
        "_panel_custom": {
            "name": _PANEL_NAME,
            "js_url": hass.data[CARD_JS_URL],
            "embed_iframe": False,
            "trust_external": False,
        },
        "entry_id": entry.entry_id,
        # loaded by the panel when an admin opens the entity editor; without it
        # the panel has no list button
        "editor_js_url": hass.data.get(EDITOR_JS_URL) if editor else None,
    }
    url = None
    if card:
        url = panel_url(entry)
        frontend.async_register_built_in_panel(
            hass,
            component_name="custom",
            sidebar_title=title,
            sidebar_icon="mdi:fire",
            frontend_url_path=url,
            config=config,
            require_admin=False,
            update=True,
        )
    elif editor:
        url = editor_url(entry)
        frontend.async_register_built_in_panel(
            hass,
            component_name="custom",
            sidebar_title=f"{title} · {_EDITOR_TITLE.get(hass.config.language[:2], _EDITOR_TITLE['en'])}",
            sidebar_icon="mdi:format-list-checks",
            frontend_url_path=url,
            # the panel shows the entity editor instead of the card
            config={**config, "mode": "entities"},
            require_admin=True,
            update=True,
        )
    _async_remove_entry_panels(hass, entry.entry_id, keep_url=url)


@callback
def async_remove_panel(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the sidebar entries (entry disabled or deleted)."""
    _async_remove_entry_panels(hass, entry.entry_id)


@callback
def async_forget_entry(hass: HomeAssistant, entry_id: str) -> None:
    """Drop the stored settings of a deleted config entry."""
    if hass.data.get(_DATA, {}).pop(entry_id, None) is not None:
        _save(hass)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/panel_config", vol.Required("entry_id"): str}
)
@callback
def ws_panel_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the card settings of the sidebar panel."""
    stored = hass.data[_DATA].get(msg["entry_id"], {})
    connection.send_result(msg["id"], stored.get("card", {}))


# card settings the gear may store: name, language, icons, manual values, order and the
# values shown on the plant page
_CARD_KEYS = (
    "title",
    "language",
    "snow",
    "icons",
    "roles",
    "names",
    "hidden",
    "extra",
    "order",
    "top",
)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel_config/save",
        vol.Required("entry_id"): str,
        vol.Required("config"): dict,
    }
)
@callback
def ws_panel_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the card settings of the sidebar panel (admins only)."""
    config = {k: v for k, v in msg["config"].items() if k in _CARD_KEYS}
    hass.data[_DATA].setdefault(msg["entry_id"], {})["card"] = config
    _save(hass)
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is not None and entry.domain == DOMAIN:
        async_update_panel(hass, entry)  # sidebar shows the new name
    connection.send_result(msg["id"], config)
