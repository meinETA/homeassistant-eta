"""Collect the raw responses of all ETA API endpoints after every discovery.

The data is stored in the Home Assistant store (one file per entry) as
{"version": 1, "instance_uuid": ..., "collected_at": ..., "responses": {...}}.
"responses" has the same format as the test fixture
tests/fixtures/api_endpoint_data.json. Endpoints which could not be read even
after the retries hold a placeholder error response (see
_api/retry.failed_raw_response). Responses which were read ignoring an
invalid HTTP status line end with a marker comment naming that status line
(see _api/raw_http.mark_status_ignored).

Setup starts a collection if nothing is stored yet, or if the stored data are
older than the last discovery (menu-tree store, entity_editor/menu_tree.py).
Only the very first collection, and one started with the button, shows the
upload notification.

A discovery hands over the responses it has read (in memory, see
async_keep_discovery_responses), so the collection after it only requests the
endpoints the discovery did not request. Requests the discovery could not read
are handed over as placeholders and not requested again, so the raw data show
what the discovery got. After a restart in between, it requests all of them.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import translation
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ..api import EtaAPI, is_failed_raw_response  # noqa: TID252
from ..const import DOMAIN, INSTANCE_UUID  # noqa: TID252
from ..entity_editor.menu_tree import async_load_menu_tree  # noqa: TID252
from .utils import create_device_name

STORAGE_VERSION = 1
# Version of the layout of the stored dict.
RAW_DATA_VERSION = 1
# we use a separate SEMAPHORE to limit the requests, because using the shared one from the config
# would cause the coordinators to fail with a timeout error
RAW_DATA_MAX_PARALLEL_REQUESTS = 2

# hass.data key of the running collection tasks, by config entry id.
# this must be a global key in case of multiple config entries
_TASKS_KEY = f"{DOMAIN}_raw_data_tasks"
# hass.data key of the responses handed over by the last discovery, by entry id
_DISCOVERY_RESPONSES_KEY = f"{DOMAIN}_raw_data_discovery_responses"

_LOGGER = logging.getLogger(__name__)

# Used if a translation is missing (the keys live in the "exceptions" category).
_FALLBACK_TEXTS = {
    "raw_data_title": "ETA: Upload Plant Data",
    "raw_data_finished": (
        "You can help further development of this integration by uploading your anonymized plant data for debugging purposes. "
        "Please click the button in the general ETA device ('{devicename} -> Upload Plant Data').\n\n"
        "This step is completely optional and no personal information is ever transmitted. "
        "You can download the integration diagnostic data to check what would be transmitted."
    ),
}


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.raw_eta_data_{entry_id}")


def _running_tasks(hass: HomeAssistant) -> dict[str, asyncio.Task[None]]:
    return hass.data.setdefault(_TASKS_KEY, {})


@callback
def async_keep_discovery_responses(
    hass: HomeAssistant, entry_id: str, responses: dict[str, str]
) -> None:
    """Keep the responses of a finished discovery for the next collection."""
    kept: dict[str, dict[str, str]] = hass.data.setdefault(_DISCOVERY_RESPONSES_KEY, {})
    if responses:
        kept[entry_id] = responses
    else:
        kept.pop(entry_id, None)


def _pop_discovery_responses(
    hass: HomeAssistant, entry_id: str
) -> dict[str, str] | None:
    return hass.data.get(_DISCOVERY_RESPONSES_KEY, {}).pop(entry_id, None)


def _device_name(hass: HomeAssistant, config: dict[str, Any]) -> str:
    """Return the name of the general ETA device as shown in the UI."""
    return create_device_name(None, config.get(CONF_NAME))


def raw_data_notification_id(entry_id: str) -> str:
    """Return the id of the persistent raw data notification of an entry."""
    return f"{DOMAIN}_raw_data_{entry_id}"


def _text(texts: dict[str, str], key: str, **placeholders: Any) -> str:
    """Return a translated notification text with filled placeholders."""
    template = texts.get(
        f"component.{DOMAIN}.exceptions.{key}.message", _FALLBACK_TEXTS[key]
    )
    try:
        return template.format(**placeholders)
    except (KeyError, IndexError, ValueError):
        # A broken translation must never break the data collection.
        return _FALLBACK_TEXTS[key].format(**placeholders)


def _outdated(stored: dict[str, Any], last_discovery: Any) -> bool:
    """Return whether stored data are older than the last discovery.

    An unknown discovery time never makes the data outdated.
    """
    discovered = (
        dt_util.parse_datetime(last_discovery)
        if isinstance(last_discovery, str)
        else None
    )
    if discovered is None:
        return False
    collected_at = stored.get("collected_at")
    collected = (
        dt_util.parse_datetime(collected_at) if isinstance(collected_at, str) else None
    )
    return collected is None or collected < discovered


async def async_start_raw_data_collection(
    hass: HomeAssistant,
    entry: ConfigEntry,
    config: dict[str, Any],
    force: bool = False,
) -> None:
    """Start collecting the raw API data if none or only outdated data are stored.

    The first collection of an entry notifies the user; one after a later
    discovery does not.

    :param force: Collect the data again and overwrite the stored data (button,
        always notifies)
    :raises HomeAssistantError: If force is set and a collection is already running
    """
    tasks = _running_tasks(hass)
    running = tasks.get(entry.entry_id)
    if running is not None and not running.done():
        if force:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="raw_data_already_running",
                translation_placeholders={"name": entry.title},
            )
        return
    # only after a discovery: the button reads everything fresh, and a skipped
    # start means they are older than the stored data
    known = _pop_discovery_responses(hass, entry.entry_id)
    if force:
        known = None
    notify = True
    if not force:
        stored = await _store(hass, entry.entry_id).async_load()
        if stored is not None:
            tree = await async_load_menu_tree(hass, entry.entry_id) or {}
            if not _outdated(stored, tree.get("last_discovery")):
                return
            _LOGGER.debug(
                "Raw API data of %s are older than the last discovery", entry.title
            )
            notify = False
    # Cancelled by Home Assistant when the entry is unloaded; nothing is stored
    # then, so the collection runs again on the next setup.
    task = entry.async_create_background_task(
        hass,
        _async_collect_raw_data(hass, entry, config, notify, known),
        f"{DOMAIN}_raw_data_{entry.entry_id}",
    )
    tasks[entry.entry_id] = task

    def _forget_task(finished: asyncio.Task[None]) -> None:
        if tasks.get(entry.entry_id) is finished:
            del tasks[entry.entry_id]

    task.add_done_callback(_forget_task)


def async_cancel_raw_data_collection(hass: HomeAssistant, entry_id: str) -> None:
    """Stop a running collection (a rediscovery starts); nothing is stored."""
    task = _running_tasks(hass).pop(entry_id, None)
    if task is not None and not task.done():
        task.cancel()


async def async_remove_raw_data(hass: HomeAssistant, entry_id: str) -> None:
    """Remove the stored raw API data of a deleted entry."""
    _pop_discovery_responses(hass, entry_id)
    await _store(hass, entry_id).async_remove()


async def async_get_raw_data_collected_at(
    hass: HomeAssistant, entry_id: str
) -> str | None:
    """Return when the stored raw API data were collected (ISO), None if unknown."""
    data = await _store(hass, entry_id).async_load()
    collected_at = (data or {}).get("collected_at")
    return collected_at if isinstance(collected_at, str) else None


async def async_get_raw_data(hass: HomeAssistant, entry: ConfigEntry) -> dict | None:
    """Load the stored raw API data and return them.

    Data collected while the entry had no UUID yet gets the entry's UUID.
    """
    data = await _store(hass, entry.entry_id).async_load()
    if data is not None and not data.get(INSTANCE_UUID):
        data[INSTANCE_UUID] = entry.data.get(INSTANCE_UUID) or ""
    return data


async def _async_collect_raw_data(
    hass: HomeAssistant,
    entry: ConfigEntry,
    config: dict[str, Any],
    notify: bool = True,
    known: dict[str, str] | None = None,
) -> None:
    """Request all endpoints, store the responses and notify the user if asked.

    :param known: Responses of the discovery before; only the others are requested
    """
    name = entry.title
    texts = await translation.async_get_translations(
        hass, hass.config.language, "exceptions", {DOMAIN}
    )
    # Own limiter, so the regular updates keep running alongside.
    eta_client = EtaAPI(
        async_get_clientsession(hass),
        config[CONF_HOST],
        config[CONF_PORT],
        request_semaphore=asyncio.Semaphore(RAW_DATA_MAX_PARALLEL_REQUESTS),
    )

    def _on_progress(message: str, progress: float | None) -> None:
        _LOGGER.debug("Raw data collection for %s: %s", name, message)

    _LOGGER.info("Starting raw API data collection for %s", name)
    try:
        responses = await eta_client.get_all_raw_responses(
            progress_callback=_on_progress, known=known
        )
    except asyncio.CancelledError:
        _LOGGER.info(
            "Raw API data collection for %s cancelled, it is retried on the next setup",
            name,
        )
        raise
    except Exception:
        _LOGGER.exception(
            "Raw API data collection for %s failed, it is retried on the next setup",
            name,
        )
        return

    count = len(responses)
    failed = sum(is_failed_raw_response(text) for text in responses.values())
    await _store(hass, entry.entry_id).async_save(
        {
            "version": RAW_DATA_VERSION,
            # A missing UUID is stored empty instead of skipping the collection. This should never happen.
            "instance_uuid": config.get(INSTANCE_UUID) or "",
            "collected_at": dt_util.utcnow().isoformat(),
            "responses": responses,
        }
    )
    _LOGGER.info(
        "Raw API data collection for %s finished: %d responses stored, %d of them failed",
        name,
        count,
        failed,
    )

    if not notify:
        return
    persistent_notification.async_create(
        hass,
        _text(texts, "raw_data_finished", devicename=_device_name(hass, config)),
        title=_text(texts, "raw_data_title"),
        notification_id=raw_data_notification_id(entry.entry_id),
    )
