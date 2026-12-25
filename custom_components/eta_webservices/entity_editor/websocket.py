"""Websocket commands and static file of the entity editor.

The editor (www/eta-entity-editor.js) is opened from the plant sidebar panel
and loaded only there, on demand; the panel gets its url in the panel config.

    eta_webservices/entity_tree             {entry_id}
        -> {tree, selection, read_only, recommended, stale_count, last_discovery,
            values_updated_at, rediscovering}
    eta_webservices/entity_values/subscribe {entry_id}
        -> events {refreshing: True}
                  {refreshing: False, values: {url: value}, updated_at}
                  {refreshing: False, error: True, updated_at}
                  {rediscovery: "running", progress}
                  {rediscovery: "failed"}
                  {rediscovery: "finished", added, removed, moved}
    eta_webservices/entity_rediscover       {entry_id}
        -> {}
    eta_webservices/entity_selection/save   {entry_id, selection, read_only}
        -> {changed}
    eta_webservices/entity_values/read      {entry_id, uris}
        -> {entry_id, results: [{uri, value, unit, fetched_at} | {uri, error, message}]}

The tree opens at once with the stored values. The subscription refreshes them
in the background if they are outdated (values.py) and sends the new ones; if
they are current, its first event carries the stored values. It also sends the
events of a rediscovery (rediscovery.py); "finished" comes once the entry is
loaded again with the new data.

entity_values/read reads a few values of the menu tree once, selected as
entities or not, and changes nothing (value_read.py).

All are admin only. Errors: not_found, not_loaded, discovery_running,
rediscovery_running (rediscover and save), tree_unavailable (entity_tree and
entity_values/read).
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
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ..const import BACKGROUND_DISCOVERY, DOMAIN, READ_ONLY  # noqa: TID252
from ..utils.issues import RENAME_RESELECT_ISSUE_PREFIX  # noqa: TID252
from .menu_tree import async_ensure_menu_tree, async_load_menu_tree, tree_uris
from .rediscovery import (
    async_start_rediscovery,
    rediscovery_progress,
    rediscovery_running,
    rediscovery_signal,
)
from .selection import (
    CHOSEN_KEYS,
    async_remove_deselected_entities,
    clean_selection,
    editor_payload,
    selection_revision,
)
from .value_read import MAX_READ_URIS, async_read_values_once
from .values import (
    async_start_value_refresh,
    display_values,
    value_refresh_running,
    values_outdated,
    values_signal,
    values_time,
)

EDITOR_URL_BASE = f"/{DOMAIN}_editor"
EDITOR_FILE = "eta-entity-editor.js"
EDITOR_JS_URL = f"{DOMAIN}_editor_js_url"
_WWW = Path(__file__).parent / "www"

ERR_NOT_LOADED = "not_loaded"
ERR_DISCOVERY_RUNNING = "discovery_running"
ERR_TREE_UNAVAILABLE = "tree_unavailable"
ERR_REDISCOVERY_RUNNING = "rediscovery_running"
ERR_SELECTION_CHANGED = "selection_changed"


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
    websocket_api.async_register_command(hass, ws_entity_values_subscribe)
    websocket_api.async_register_command(hass, ws_entity_rediscover)
    websocket_api.async_register_command(hass, ws_entity_selection_save)
    websocket_api.async_register_command(hass, ws_entity_values_read)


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
    updated = values_time(stored)
    connection.send_result(
        msg["id"],
        {
            **editor_payload(stored["tree"], config, stored.get("values")),
            "last_discovery": stored.get("last_discovery"),
            "values_updated_at": updated.isoformat() if updated else None,
            "rediscovering": rediscovery_running(hass, entry.entry_id),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity_values/subscribe",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_entity_values_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the current values; refresh them first if they are outdated."""
    loaded = _loaded_entry(hass, connection, msg)
    if loaded is None:
        return
    entry, runtime = loaded

    @callback
    def forward(event: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], event))

    unsubs = [
        async_dispatcher_connect(hass, signal(entry.entry_id), forward)
        for signal in (values_signal, rediscovery_signal)
    ]

    @callback
    def unsubscribe() -> None:
        for unsub in unsubs:
            unsub()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])

    stored = await async_load_menu_tree(hass, entry.entry_id)
    rediscovering = rediscovery_running(hass, entry.entry_id)
    if rediscovering:
        forward(
            {
                "rediscovery": "running",
                "progress": rediscovery_progress(hass, entry.entry_id),
            }
        )
    if not rediscovering and (
        value_refresh_running(hass, entry.entry_id)
        or (stored is not None and values_outdated(stored))
    ):
        # before the start: an eager refresh may send its result right away
        forward({"refreshing": True})
        async_start_value_refresh(hass, entry, runtime, stored)
        return
    updated = values_time(stored)
    # another editor may have refreshed them since this one loaded the tree;
    # during a rediscovery, the stored values are all there is for now
    forward(
        {
            "refreshing": False,
            "values": display_values((stored or {}).get("values")),
            "updated_at": updated.isoformat() if updated else None,
        }
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/entity_rediscover", vol.Required("entry_id"): str}
)
@callback
def ws_entity_rediscover(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a rediscovery of all endpoints in the background."""
    loaded = _loaded_entry(hass, connection, msg)
    if loaded is None:
        return
    entry, runtime = loaded
    if not async_start_rediscovery(hass, entry, runtime):
        connection.send_error(
            msg["id"], ERR_REDISCOVERY_RUNNING, "A rediscovery is already running"
        )
        return
    connection.send_result(msg["id"], {})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity_selection/save",
        vol.Required("entry_id"): str,
        vol.Required("selection"): {vol.Optional(key): [str] for key in CHOSEN_KEYS},
        vol.Required("read_only"): bool,
        # from entity_tree: the save is refused if the selection changed meanwhile
        vol.Optional("revision"): str,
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
    if rediscovery_running(hass, entry.entry_id):
        # the reload after saving would cancel it
        connection.send_error(
            msg["id"], ERR_REDISCOVERY_RUNNING, "A rediscovery is running"
        )
        return
    config = {**entry.data, **entry.options}
    if "revision" in msg and msg["revision"] != selection_revision(config):
        connection.send_error(
            msg["id"],
            ERR_SELECTION_CHANGED,
            "The selection changed since the editor was opened",
        )
        return
    read_only = msg["read_only"]
    selection = clean_selection(config, msg["selection"], read_only)

    async_remove_deselected_entities(hass, entry.entry_id, config, selection)
    # the selection was reviewed, so the reselect hint after a rename is done
    ir.async_delete_issue(
        hass, DOMAIN, f"{RENAME_RESELECT_ISSUE_PREFIX}{entry.entry_id}"
    )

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


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity_values/read",
        vol.Required("entry_id"): str,
        vol.Required("uris"): vol.All([str], vol.Length(min=1, max=MAX_READ_URIS)),
    }
)
@websocket_api.async_response
async def ws_entity_values_read(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read values of the menu tree once, fresh from the terminal."""
    loaded = _loaded_entry(hass, connection, msg)
    if loaded is None:
        return
    entry, runtime = loaded
    # only the stored tree: reading the whole menu is not what this is for
    stored = await async_load_menu_tree(hass, entry.entry_id)
    if stored is None:
        connection.send_error(
            msg["id"], ERR_TREE_UNAVAILABLE, "The menu of the terminal is unavailable"
        )
        return
    results = await async_read_values_once(
        hass, runtime, tree_uris(stored["tree"]), msg["uris"]
    )
    connection.send_result(msg["id"], {"entry_id": entry.entry_id, "results": results})
