"""Endpoint discovery running in the background after the entry is set up.

The config flow can create an entry with BACKGROUND_DISCOVERY set instead of
discovering all endpoints itself (which takes several minutes). The discovery
then runs here; the results are stored in the entry, which triggers a reload so
all platforms create the new entities.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import translation
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import EtaAPI, ETAEndpoint, MenuNode
from .const import (
    BACKGROUND_DISCOVERY,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DOMAIN,
    ENABLE_DEBUG_LOGGING,
    FLOAT_DICT,
    FORCE_LEGACY_MODE,
    MAX_PARALLEL_REQUESTS,
    PAUSE_COORDINATORS_START_TIMESTAMP,
    PENDING_DICT,
    PRESET,
    PRESET_ALL,
    REQUEST_SEMAPHORE,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from .entity_editor.menu_tree import async_remove_menu_tree, async_save_menu_tree
from .entity_editor.selection import CHOSEN_KEYS, preset_selection
from .utils.progress import ProgressThrottle
from .utils.raw_data import async_keep_discovery_responses
from .utils.read_only import is_read_only

_LOGGER = logging.getLogger(__name__)

# Keys holding the discovery result; stale copies in the options would shadow
# the new data, because setup merges the options over the data.
_DISCOVERY_RESULT_KEYS = (
    FLOAT_DICT,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
    PENDING_DICT,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CHOSEN_PENDING_SENSORS,
)

# Used if a translation is missing (the keys live in the "exceptions" category).
_FALLBACK_TEXTS = {
    "discovery_title": "ETA: entity discovery",
    "discovery_progress": "Searching for entities of {name}: {percent} %.",
    "discovery_finished": (
        "Entity discovery for {name} finished: {count} entities were added. "
        "Choose which values become entities with the list button in the ETA "
        "sidebar panel of {name}."
    ),
    "discovery_legacy_mode": (
        "The terminal does not support API v1.2, so the compatibility mode was used."
    ),
    "discovery_varinfo_fallback": (
        "The terminal reports API v1.2, but its metadata (varinfo) could not be "
        "read, so the compatibility mode was used."
    ),
    "discovery_unread_endpoints": (
        "{count} values could not be read from the terminal, even after several "
        "retries, so their entities are missing. Once the terminal is reachable "
        'again, search for them with the "Rediscover" button in the entity '
        "editor of {name}."
    ),
    "rediscovery_finished": (
        "Entity rediscovery for {name} finished.\n\n"
        "- New: {added}\n"
        "- Moved to another category: {moved}\n"
        "- No longer available: {removed}\n"
        "- Could not be read (terminal not reachable): {unread}"
    ),
    "rediscovery_unread_endpoints": (
        "The values which could not be read were kept unchanged. Start the "
        "rediscovery again once the terminal is reachable."
    ),
    "rediscovery_failed": (
        "Entity rediscovery for {name} failed, the entities were not changed. "
        "See the log for details."
    ),
    "discovery_failed": (
        "Entity discovery for {name} failed. It is retried on the next restart "
        "or reload of the integration. See the log for details."
    ),
}


@dataclass
class DiscoveryResult:
    """Endpoints, menu tree, raw API responses and end time of one discovery."""

    dicts: dict[str, dict[str, ETAEndpoint]]
    menu_tree: list[MenuNode] = field(default_factory=list)
    is_new_api: bool = True
    finished_at: str = ""
    # raw response text by path, for the raw data collection afterwards
    raw_responses: dict[str, str] = field(default_factory=dict)
    # URIs which could not be read even after the retries (terminal not reachable)
    unread_uris: set[str] = field(default_factory=set)
    # the terminal reports API v1.2, but the compatibility mode was used
    # because no varinfo request could be read
    varinfo_fallback: bool = False


async def async_discover_endpoints(
    hass: HomeAssistant,
    config: dict[str, Any],
    progress_callback: Callable[[str, float | None], None] | None = None,
) -> DiscoveryResult:
    """Discover all endpoints of the terminal (several minutes).

    The coordinators skip their updates meanwhile (they would time out waiting
    for the request semaphore, which is shared with them).
    """
    dicts: dict[str, dict[str, ETAEndpoint]] = {
        key: {}
        for key in (FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT, PENDING_DICT)
    }
    menu_tree: list[MenuNode] = []
    raw_responses: dict[str, str] = {}
    unread_endpoints: dict[str, BaseException] = {}
    eta_client = EtaAPI(
        async_get_clientsession(hass),
        config[CONF_HOST],
        config[CONF_PORT],
        max_concurrent_requests=config.get(
            MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS
        ),
        request_semaphore=config.get(REQUEST_SEMAPHORE),
    )
    config[PAUSE_COORDINATORS_START_TIMESTAMP] = time.time()
    try:
        is_new_api = await eta_client.get_all_sensors(
            config.get(FORCE_LEGACY_MODE, False),
            dicts[FLOAT_DICT],
            dicts[SWITCHES_DICT],
            dicts[TEXT_DICT],
            dicts[WRITABLE_DICT],
            dicts[PENDING_DICT],
            progress_callback=progress_callback,
            stable_id=config.get(STABLE_ID),
            menu_tree=menu_tree,
            raw_responses=raw_responses,
            unread_endpoints=unread_endpoints,
        )
    finally:
        config[PAUSE_COORDINATORS_START_TIMESTAMP] = None
    return DiscoveryResult(
        dicts=dicts,
        menu_tree=menu_tree,
        is_new_api=bool(is_new_api),
        finished_at=dt_util.utcnow().isoformat(),
        raw_responses=raw_responses,
        unread_uris=set(unread_endpoints),
        varinfo_fallback=eta_client.varinfo_fallback,
    )


def discovery_notification_id(entry_id: str) -> str:
    """Return the id of the persistent discovery notification of an entry."""
    return f"{DOMAIN}_discovery_{entry_id}"


async def async_notification_texts(hass: HomeAssistant) -> dict[str, str]:
    """Load the translated notification texts (the "exceptions" category)."""
    return await translation.async_get_translations(
        hass, hass.config.language, "exceptions", {DOMAIN}
    )


def notification_text(texts: dict[str, str], key: str, **placeholders: Any) -> str:
    """Return a translated notification text with filled placeholders."""
    template = texts.get(
        f"component.{DOMAIN}.exceptions.{key}.message", _FALLBACK_TEXTS[key]
    )
    try:
        return template.format(**placeholders)
    except (KeyError, IndexError, ValueError):
        # A broken translation must never stop the discovery.
        return _FALLBACK_TEXTS[key].format(**placeholders)


async def async_run_background_discovery(
    hass: HomeAssistant, entry: ConfigEntry, config: dict[str, Any]
) -> None:
    """Discover all endpoints and store them in the config entry.

    Cancelled by Home Assistant when the entry is unloaded or HA shuts down; the
    BACKGROUND_DISCOVERY flag then stays set, so the discovery runs again on the
    next setup.
    """
    notification_id = discovery_notification_id(entry.entry_id)
    texts = await async_notification_texts(hass)
    title = notification_text(texts, "discovery_title")
    name = entry.title

    @callback
    def _notify(message: str) -> None:
        persistent_notification.async_create(
            hass, message, title=title, notification_id=notification_id
        )

    @callback
    def _report(percent: int) -> None:
        _notify(
            notification_text(texts, "discovery_progress", name=name, percent=percent)
        )

    @callback
    def _on_progress(message: str, progress: float | None) -> None:
        _LOGGER.debug("Background discovery progress: %s", message)
        # the notification follows at most every PROGRESS_INTERVAL seconds
        throttle.update(progress)

    # The config flow used to raise the log level while it discovered the
    # endpoints; do the same here, because the flow is already finished.
    package_logger = _LOGGER.parent
    old_log_level: int | None = None
    if config.get(ENABLE_DEBUG_LOGGING) and package_logger is not None:
        old_log_level = package_logger.level
        package_logger.setLevel(logging.DEBUG)

    _report(0)
    throttle = ProgressThrottle(hass, _report)
    _LOGGER.info("Starting background endpoint discovery for %s", name)

    try:
        result = await async_discover_endpoints(hass, config, _on_progress)
    except asyncio.CancelledError:
        _LOGGER.info(
            "Background endpoint discovery for %s cancelled, it is retried on the next setup",
            name,
        )
        persistent_notification.async_dismiss(hass, notification_id)
        raise
    except Exception:
        _LOGGER.exception("Background endpoint discovery for %s failed", name)
        _notify(notification_text(texts, "discovery_failed", name=name))
        return
    finally:
        throttle.close()
        if old_log_level is not None and package_logger is not None:
            package_logger.setLevel(old_log_level)

    dicts = result.dicts
    menu_tree = result.menu_tree
    # Select by the preset chosen in the config flow; entries created before
    # the presets existed select everything, as they always did.
    chosen_lists = preset_selection(
        dicts,
        config.get(PRESET, PRESET_ALL),
        is_read_only(config),
    )
    chosen = [chosen_lists[key] for key in CHOSEN_KEYS]
    new_data = {
        **entry.data,
        **dicts,
        CHOSEN_FLOAT_SENSORS: chosen[0],
        CHOSEN_SWITCHES: chosen[1],
        CHOSEN_TEXT_SENSORS: chosen[2],
        CHOSEN_WRITABLE_SENSORS: chosen[3],
        CHOSEN_PENDING_SENSORS: chosen[4],
    }
    new_data.pop(BACKGROUND_DISCOVERY, None)
    new_data.pop(PRESET, None)
    new_options = {
        key: value
        for key, value in entry.options.items()
        if key not in _DISCOVERY_RESULT_KEYS
    }

    count = sum(len(chosen_list) for chosen_list in chosen)
    _LOGGER.info(
        "Background endpoint discovery for %s finished: %d entities found", name, count
    )
    message = notification_text(texts, "discovery_finished", name=name, count=count)
    if result.varinfo_fallback:
        message += "\n\n" + notification_text(texts, "discovery_varinfo_fallback")
    elif not result.is_new_api:
        message += "\n\n" + notification_text(texts, "discovery_legacy_mode")
    if result.unread_uris:
        message += "\n\n" + notification_text(
            texts,
            "discovery_unread_endpoints",
            name=name,
            count=len(result.unread_uris),
        )
    _notify(message)

    # The tree has its own store, so saving it does not reload the entry. It
    # must happen before the entry update below, which cancels this task.
    try:
        if menu_tree:
            await async_save_menu_tree(
                hass, entry.entry_id, menu_tree, last_discovery=result.finished_at
            )
        else:
            # never keep a tree that does not belong to the new data; the next
            # setup builds it again
            await async_remove_menu_tree(hass, entry.entry_id)
    except Exception:
        _LOGGER.exception("Storing the menu tree of %s failed", name)

    # the raw data collection after the reload only reads what is missing
    async_keep_discovery_responses(hass, entry.entry_id, result.raw_responses)
    # Must be the last statement: the update listener reloads the entry, which
    # cancels this task. Nothing is awaited afterwards, so that is harmless.
    hass.config_entries.async_update_entry(entry, data=new_data, options=new_options)
