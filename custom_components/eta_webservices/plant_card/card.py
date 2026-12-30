"""Dashboard card: static files, frontend registration and topology API."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from ..analytics import ANALYTICS_DATA, missing_sources  # noqa: TID252
from ..const import DOMAIN, STABLE_ID  # noqa: TID252
from .tab_visibility import visible_tabs
from .topology import async_get_topology

CARD_URL_BASE = f"/{DOMAIN}_static"
CARD_FILE = "eta-plant-card.js"
CARD_JS_URL = f"{DOMAIN}_card_js_url"
# analytics tab of the card, loaded by the card when the tab opens
ANALYTICS_FILE = "eta-analytics.js"
# winter effect, loaded by the card from its own URL (same version query)
SNOW_FILE = "eta-snow.js"
ANALYTICS_JS_URL = f"{DOMAIN}_analytics_js_url"
_WWW = Path(__file__).parent / "www"


async def async_setup_card(hass: HomeAssistant, version: str) -> None:
    """Serve the card bundle and load it in every dashboard."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL_BASE, str(_WWW), cache_headers=False)]
    )
    # Content hash in the URL: browsers reload the card whenever it changes. The snow
    # module takes the card's query, so its content counts in the hash as well.
    digest = await hass.async_add_executor_job(
        _file_digest, _WWW / CARD_FILE, _WWW / SNOW_FILE
    )
    hass.data[CARD_JS_URL] = f"{CARD_URL_BASE}/{CARD_FILE}?v={version}-{digest}"
    digest = await hass.async_add_executor_job(_file_digest, _WWW / ANALYTICS_FILE)
    hass.data[ANALYTICS_JS_URL] = (
        f"{CARD_URL_BASE}/{ANALYTICS_FILE}?v={version}-{digest}"
    )
    add_extra_js_url(hass, hass.data[CARD_JS_URL])
    websocket_api.async_register_command(hass, ws_topology)
    websocket_api.async_register_command(hass, ws_analytics)
    websocket_api.async_register_command(hass, ws_delivery_save)
    websocket_api.async_register_command(hass, ws_delivery_delete)
    websocket_api.async_register_command(hass, ws_delivery_rescan)


def _file_digest(*paths: Path) -> str:
    sha = hashlib.sha256()
    for path in paths:
        sha.update(path.read_bytes())
    return sha.hexdigest()[:8]


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/topology"})
@callback
def ws_topology(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the detected plant topology of all ETA entries."""
    plants = async_get_topology(hass)
    for plant in plants:
        tabs = visible_tabs(hass, plant["entry_id"], connection.user)
        plant["tab_visibility"] = tabs
        plant["statistics"] = tabs["analytics"]  # older cards
    connection.send_result(msg["id"], plants)


def _view(hass: HomeAssistant, coordinator) -> dict[str, Any]:
    """Data of the analytics tab plus the url of its script."""
    return {**coordinator.view(), "js": hass.data.get(ANALYTICS_JS_URL)}


def _coordinator(hass: HomeAssistant, entry_id: str):
    return hass.data.get(ANALYTICS_DATA, {}).get(entry_id)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/analytics", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_analytics(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return what the analytics tab shows (None without computed values)."""
    coordinator = _coordinator(hass, msg["entry_id"])
    if coordinator is None:
        # no computed values at all: say what the plant has but is not selected
        conf = hass.data.get(DOMAIN, {}).get(msg["entry_id"])
        entry = hass.config_entries.async_get_entry(msg["entry_id"])
        if not isinstance(conf, dict) or entry is None:
            connection.send_result(msg["id"], None)
            return
        stable = entry.data.get(STABLE_ID) or str(
            entry.data.get(CONF_HOST, "")
        ).replace(".", "_")
        status = missing_sources(conf, stable)
        status["state"] = "missing" if status["missing"] else "no_source"
        connection.send_result(
            msg["id"], {"status": status, "js": hass.data.get(ANALYTICS_JS_URL)}
        )
        return
    if coordinator.deliveries:
        await coordinator.deliveries.async_load()
    connection.send_result(msg["id"], _view(hass, coordinator))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/delivery/save",
        vol.Required("entry_id"): str,
        # not "id": that is the id of the websocket message
        vol.Optional("delivery_id"): vol.Any(str, None),
        vol.Required("day"): cv.date,
        # kg, or rm of log wood (can be below one)
        vol.Required("kg"): vol.All(vol.Coerce(float), vol.Range(min=0.1)),
        # as entered (e.g. 40 srm of wood chips); kg holds the amount in the fuel unit
        vol.Optional("unit"): vol.Any(None, vol.In(["kg", "t", "srm", "rm"])),
        vol.Optional("amount"): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=0))
        ),
        vol.Optional("price"): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=0))
        ),
    }
)
@websocket_api.async_response
async def ws_delivery_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add a delivery or change one (admins only)."""
    coordinator = _coordinator(hass, msg["entry_id"])
    if not coordinator or not coordinator.deliveries:
        connection.send_error(msg["id"], "not_found", "no pellet consumption")
        return
    await coordinator.deliveries.async_load()
    await coordinator.deliveries.async_set(
        msg.get("delivery_id"),
        msg["day"].isoformat(),
        msg["kg"],
        msg.get("price"),
        unit=msg.get("unit"),
        amount=msg.get("amount"),
    )
    await coordinator.async_refresh()
    connection.send_result(msg["id"], _view(hass, coordinator))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/delivery/delete",
        vol.Required("entry_id"): str,
        vol.Required("delivery_id"): str,
    }
)
@websocket_api.async_response
async def ws_delivery_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove a delivery; a detected one stays ignored (admins only)."""
    coordinator = _coordinator(hass, msg["entry_id"])
    if not coordinator or not coordinator.deliveries:
        connection.send_error(msg["id"], "not_found", "no pellet consumption")
        return
    await coordinator.deliveries.async_load()
    await coordinator.deliveries.async_dismiss(msg["delivery_id"])
    await coordinator.async_refresh()
    connection.send_result(msg["id"], _view(hass, coordinator))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delivery/rescan", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_delivery_rescan(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Search the store history for deliveries again (admins only)."""
    coordinator = _coordinator(hass, msg["entry_id"])
    if not coordinator or not coordinator.deliveries:
        connection.send_error(msg["id"], "not_found", "no pellet consumption")
        return
    found = await coordinator.async_rescan()
    connection.send_result(msg["id"], {"found": found, **_view(hass, coordinator)})
