"""Per-plant tab preferences shared by the sidebar and dashboard cards."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from typing import Any

import voluptuous as vol

from homeassistant.auth import EVENT_USER_REMOVED, EVENT_USER_UPDATED
from homeassistant.auth.models import User
from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)

from ..const import DOMAIN, PANEL_DATA, PANEL_STORE  # noqa: TID252

TABS = ("control", "analytics")
_KEY = "tab_visibility"
_COMMAND = f"{DOMAIN}/tab_visibility"


def _signal(entry_id: str) -> str:
    return f"{_COMMAND}/{entry_id}"


def _defaults(is_admin: bool) -> dict[str, bool]:
    return {"control": is_admin, "analytics": True}


def _overrides(hass: HomeAssistant, entry_id: str) -> dict[str, dict[str, bool]]:
    return hass.data.get(PANEL_DATA, {}).get(entry_id, {}).get(_KEY, {})


def visible_tabs(hass: HomeAssistant, entry_id: str, user: User) -> dict[str, bool]:
    """Resolve the two optional tabs for the authenticated viewer."""
    return {**_defaults(user.is_admin), **_overrides(hass, entry_id).get(user.id, {})}


async def _accounts(hass: HomeAssistant) -> list[User]:
    return [
        user for user in await hass.auth.async_get_users() if not user.system_generated
    ]


async def async_setup_tab_visibility(hass: HomeAssistant) -> None:
    """Migrate the old Analytics switch once and watch for account removal."""
    plants = hass.data[PANEL_DATA]
    if any("card_statistics" in plant for plant in plants.values()):
        users = await _accounts(hass)
        for plant in plants.values():
            if not plant.pop("card_statistics", True):
                overrides = plant.setdefault(_KEY, {})
                for user in users:
                    overrides.setdefault(user.id, {}).setdefault("analytics", False)
        await hass.data[PANEL_STORE].async_save(plants)

    @callback
    def remove_user(event: Event) -> None:
        changed = False
        for plant in plants.values():
            if plant.get(_KEY, {}).pop(event.data["user_id"], None) is not None:
                changed = True
        if changed:
            hass.data[PANEL_STORE].async_delay_save(lambda: plants, 1)

    hass.bus.async_listen(EVENT_USER_REMOVED, remove_user)
    for command in (ws_get, ws_save, ws_subscribe):
        websocket_api.async_register_command(hass, command)


async def async_user_settings(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """Build the two admin editors' common snapshot, including changes of role."""
    users = sorted(
        await _accounts(hass), key=lambda u: ((u.name or "").casefold(), u.id)
    )
    counts = Counter((user.name or "").casefold() for user in users)
    rows = []
    for user in users:
        name = user.name or user.id
        if user.name and counts[name.casefold()] > 1:
            name = f"{name} ({user.id[-8:]})"
        rows.append(
            {
                "id": user.id,
                "name": name,
                "is_admin": user.is_admin,
                **visible_tabs(hass, entry_id, user),
            }
        )
    # A reset can change a stored exception without changing the effective value.
    state = json.dumps([rows, _overrides(hass, entry_id)], sort_keys=True)
    return {"users": rows, "revision": hashlib.sha256(state.encode()).hexdigest()[:16]}


@callback
def async_save_user_settings(
    hass: HomeAssistant,
    entry_id: str,
    current: dict[str, Any],
    revision: str,
    selections: dict[str, Any],
) -> str | None:
    """Apply both checklists against a freshly read snapshot or return an error."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        return "not_found"
    if revision != current["revision"]:
        return "visibility_changed"
    selected = {tab: set(selections[tab]) for tab in TABS}
    reset = set(selections.get("reset", []))
    ids = {user["id"] for user in current["users"]}
    if not reset <= ids or any(not values <= ids for values in selected.values()):
        return "invalid_user"

    previous = _overrides(hass, entry_id)
    updated = {}
    for user in current["users"]:
        uid = user["id"]
        defaults = _defaults(user["is_admin"])
        values = {}
        for tab in TABS:
            checked = uid in selected[tab]
            # Keep untouched exceptions through promotions and demotions, even
            # when they currently coincide with the role's default.
            if checked != defaults[tab] or (
                uid not in reset
                and tab in previous.get(uid, {})
                and checked == user[tab]
            ):
                values[tab] = checked
        if values:
            updated[uid] = values

    if updated != previous:
        plants = hass.data[PANEL_DATA]
        plants.setdefault(entry_id, {})[_KEY] = updated
        hass.data[PANEL_STORE].async_delay_save(lambda: plants, 1)
        async_dispatcher_send(hass, _signal(entry_id))
    return None


def _valid_entry(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> bool:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is not None and entry.domain == DOMAIN:
        return True
    connection.send_error(msg["id"], "not_found", "Unknown ETA plant")
    return False


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{_COMMAND}/get", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_get(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Show accounts and effective settings to an administrator."""
    if _valid_entry(hass, connection, msg):
        connection.send_result(
            msg["id"], await async_user_settings(hass, msg["entry_id"])
        )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{_COMMAND}/save",
        vol.Required("entry_id"): str,
        vol.Required("revision"): str,
        vol.Required("control"): [str],
        vol.Required("analytics"): [str],
        vol.Optional("reset"): [str],
    }
)
@websocket_api.async_response
async def ws_save(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Save the sidebar dialog using the same checks as the options flow."""
    entry_id = msg["entry_id"]
    current = await async_user_settings(hass, entry_id)
    error = async_save_user_settings(hass, entry_id, current, msg["revision"], msg)
    if error:
        connection.send_error(msg["id"], error, "Could not save tab visibility")
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{_COMMAND}/subscribe", vol.Required("entry_id"): str}
)
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Send only this viewer's settings, initially and whenever they change."""
    if not _valid_entry(hass, connection, msg):
        return
    entry_id = msg["entry_id"]
    last = None

    @callback
    def send() -> None:
        nonlocal last
        tabs = visible_tabs(hass, entry_id, connection.user)
        if tabs != last:
            connection.send_message(websocket_api.event_message(msg["id"], tabs))
            last = tabs

    @callback
    def user_updated(event: Event) -> None:
        if event.data["user_id"] == connection.user.id:
            send()

    stop_settings = async_dispatcher_connect(hass, _signal(entry_id), send)
    stop_user = hass.bus.async_listen(EVENT_USER_UPDATED, user_updated)

    @callback
    def unsubscribe() -> None:
        stop_settings()
        stop_user()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])
    send()
