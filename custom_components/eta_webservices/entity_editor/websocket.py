"""Websocket commands and static file of the entity editor.

The editor (www/eta-entity-editor.js) is opened from the plant sidebar panel
and loaded only there, on demand; the panel gets its url in the panel config.

    eta_webservices/entity_tree            {entry_id}
        -> {tree, selection, read_only, recommended, stale_count, last_discovery}
    eta_webservices/entity_selection/save  {entry_id, selection, read_only}
        -> {changed}

Both are admin only. Errors: not_found, not_loaded, discovery_running,
tree_unavailable.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from ..const import BACKGROUND_DISCOVERY, DOMAIN, READ_ONLY  # noqa: TID252
from .menu_tree import async_ensure_menu_tree, async_load_menu_tree
from .selection import (
    CHOSEN_KEYS,
    async_remove_deselected_entities,
    clean_selection,
    editor_payload,
)

EDITOR_URL_BASE = f"/{DOMAIN}_editor"
EDITOR_FILE = "eta-entity-editor.js"
EDITOR_JS_URL = f"{DOMAIN}_editor_js_url"
_WWW = Path(__file__).parent / "www"

ERR_NOT_LOADED = "not_loaded"
ERR_DISCOVERY_RUNNING = "discovery_running"
ERR_TREE_UNAVAILABLE = "tree_unavailable"


async def async_setup_entity_editor(hass: HomeAssistant, version: str) -> None:
    """Serve the editor file and register its websocket commands."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(EDITOR_URL_BASE, str(_WWW), cache_headers=False)]
    )
    # Content hash in the url: browsers reload the editor whenever it changes.
    digest = await hass.async_add_executor_job(_file_digest, _WWW / EDITOR_FILE)
    hass.data[EDITOR_JS_URL] = f"{EDITOR_URL_BASE}/{EDITOR_FILE}?v={version}-{digest}"
    async_register_commands(hass)


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the websocket commands of the editor."""
    websocket_api.async_register_command(hass, ws_entity_tree)
    websocket_api.async_register_command(hass, ws_entity_selection_save)


def _loaded_entry(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> tuple[ConfigEntry, dict[str, Any]] | None:
    """Return the entry and its runtime config, or send an error and None."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Config entry not found"
        )
        return None
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if runtime is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Config entry not loaded")
        return None
    if entry.data.get(BACKGROUND_DISCOVERY):
        connection.send_error(
            msg["id"], ERR_DISCOVERY_RUNNING, "Entity discovery still running"
        )
        return None
    return entry, runtime


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/entity_tree", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_entity_tree(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the menu tree with the stored values and the current selection."""
    loaded = _loaded_entry(hass, connection, msg)
    if loaded is None:
        return
    entry, runtime = loaded
    stored = await async_load_menu_tree(hass, entry.entry_id)
    if stored is None:
        # not built yet (e.g. terminal offline on the first start): try once now
        await async_ensure_menu_tree(hass, entry, runtime)
        stored = await async_load_menu_tree(hass, entry.entry_id)
    if stored is None:
        connection.send_error(
            msg["id"], ERR_TREE_UNAVAILABLE, "The menu of the terminal is unavailable"
        )
        return
    config = {**entry.data, **entry.options}
    connection.send_result(
        msg["id"],
        {
            **editor_payload(stored["tree"], config),
            "last_discovery": stored.get("last_discovery"),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity_selection/save",
        vol.Required("entry_id"): str,
        vol.Required("selection"): {vol.Optional(key): [str] for key in CHOSEN_KEYS},
        vol.Required("read_only"): bool,
    }
)
@websocket_api.async_response
async def ws_entity_selection_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the chosen entities; the entry reloads if anything changed."""
    loaded = _loaded_entry(hass, connection, msg)
    if loaded is None:
        return
    entry, _runtime = loaded
    config = {**entry.data, **entry.options}
    read_only = msg["read_only"]
    selection = clean_selection(config, msg["selection"], read_only)

    async_remove_deselected_entities(hass, entry.entry_id, config, selection)
    # the selection was reviewed, so the reselect hint after a rename is done
    ir.async_delete_issue(hass, DOMAIN, f"rename_reselect_{entry.entry_id}")

    changed = bool(config.get(READ_ONLY, False)) != read_only or any(
        list(config.get(key) or []) != selection[key] for key in CHOSEN_KEYS
    )
    if changed:
        # always explicit: after a rename a True may sit in entry.data, and
        # only the options override it
        options = {**entry.options, **selection, READ_ONLY: read_only}
        # the update listener reloads the entry
        hass.config_entries.async_update_entry(entry, options=options)
    connection.send_result(msg["id"], {"changed": changed})
