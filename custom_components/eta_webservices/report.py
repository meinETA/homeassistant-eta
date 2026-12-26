"""Report a problem: a text of the user, sent sealed with the plant data.

The user may add an email address for the answer.

    eta_webservices/report {entry_id, text, email, history}
        -> {}

The window is part of the card file (www/eta-plant-card.js) and opens from the
entity editor and the card settings. Admin only; nothing is sent before the user
presses one of its buttons. The error codes are the translation keys of
upload.py; the window has its own texts for them.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .upload import async_upload_entry

MAX_TEXT = 4000
ERR_FAILED = "upload_failed"

_LOGGER = logging.getLogger(__name__)


@callback
def async_setup_report(hass: HomeAssistant) -> None:
    """Register the websocket command."""
    websocket_api.async_register_command(hass, ws_report)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/report",
        vol.Required("entry_id"): str,
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=MAX_TEXT)),
        vol.Optional("email", default=""): vol.Any(
            "", vol.All(str, vol.Length(max=254), vol.Email())
        ),
        vol.Optional("history", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_report(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the text with the plant data; works for an entry that failed to load too."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Config entry not found"
        )
        return
    report = {"text": msg["text"]}
    if msg["email"]:
        report["email"] = msg["email"]
    try:
        await async_upload_entry(
            hass, entry, with_history=msg["history"], report=report
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], err.translation_key or ERR_FAILED, str(err))
        return
    except Exception:
        _LOGGER.exception("Problem report failed")
        connection.send_error(msg["id"], ERR_FAILED, "Problem report failed")
        return
    connection.send_result(msg["id"], {})
