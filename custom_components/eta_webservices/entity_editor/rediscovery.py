"""Rediscovery of all endpoints, started from the entity editor.

Runs in the background (several minutes); the editor shows its progress, and
a notification sums up the result (or tells that it failed). The result is merged into the stored
endpoint data:

- new values are added, but not chosen,
- values the terminal no longer offers are removed (also from the selection),
- values which are still in the menu of the terminal, but have no value at the
  moment ("xxx"), are kept unchanged (and stay chosen if they were),
- values which could not be read (terminal not reachable, even after the
  retries) are kept unchanged,
- a value that moved to another category stays chosen in its new category,
- all stored values get the metadata and value of the discovery.

Storing the result reloads the entry, which cancels the task. The result for
the editor is therefore sent from the next setup (async_announce_result), when
the entry is loaded with the new data. Events on the dispatcher signal:

    {"rediscovery": "running", "progress": 0..100}
    {"rediscovery": "failed"}
    {"rediscovery": "finished", "added": n, "removed": n, "moved": n, "unread": n}
"""

from __future__ import annotations

import asyncio
from collections.abc import Collection, Mapping
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send

from ..api import ETAEndpoint  # noqa: TID252
from ..const import (  # noqa: TID252
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
    DOMAIN,
    FLOAT_DICT,
    PENDING_DICT,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from ..discovery import (  # noqa: TID252
    async_discover_endpoints,
    async_notification_texts,
    discovery_notification_id,
    notification_text,
)
from ..utils.progress import ProgressThrottle  # noqa: TID252
from ..utils.raw_data import (  # noqa: TID252
    async_cancel_raw_data_collection,
    async_keep_discovery_responses,
    async_start_raw_data_collection,
)
from ..utils.read_only import is_read_only  # noqa: TID252
from .menu_tree import async_remove_menu_tree, async_save_menu_tree, tree_uris
from .selection import CHOSEN_KEYS, async_remove_deselected_entities, clean_selection
from .values import async_cancel_value_refresh

_LOGGER = logging.getLogger(__name__)

# endpoint dict -> its chosen list
CATEGORIES: dict[str, str] = {
    FLOAT_DICT: CHOSEN_FLOAT_SENSORS,
    SWITCHES_DICT: CHOSEN_SWITCHES,
    TEXT_DICT: CHOSEN_TEXT_SENSORS,
    WRITABLE_DICT: CHOSEN_WRITABLE_SENSORS,
    PENDING_DICT: CHOSEN_PENDING_SENSORS,
}
_CATEGORY_NAMES = {
    FLOAT_DICT: "float sensors",
    SWITCHES_DICT: "switches",
    TEXT_DICT: "text sensors",
    WRITABLE_DICT: "writable sensors",
    PENDING_DICT: "pending sensors",
}

# hass.data keys: entry_id -> state of a running rediscovery / result to announce
_RUNNING = f"{DOMAIN}_rediscovery"
_RESULTS = f"{DOMAIN}_rediscovery_result"


def rediscovery_signal(entry_id: str) -> str:
    """Return the dispatcher signal with the rediscovery events of an entry."""
    return f"{DOMAIN}_rediscovery_{entry_id}"


# ---------------------------------------------------------------------------
# merging the result into the stored data
# ---------------------------------------------------------------------------


def verify_pending_sensors(
    new_pending: dict[str, Any],
    new_float: dict[str, Any],
    current_float: Mapping[str, Any],
) -> int:
    """Move pending values that are already regular sensors back to the sensors.

    Pending values are only promoted to float sensors, so only those are checked.
    Returns the number of moved values.
    """
    moved = 0
    for key in list(new_pending):
        if key in current_float:
            del new_pending[key]
            new_float[key] = current_float[key]
            moved += 1
    _LOGGER.info(
        "Verified pending sensors, removed %i sensors which are now available as "
        "regular sensors from the pending sensors list",
        moved,
    )
    return moved


def handle_new_sensors(
    data: dict[str, Any], new: Mapping[str, dict[str, Any]]
) -> dict[str, Any]:
    """Add the values the stored data do not know yet; return them."""
    added: dict[str, Any] = {}
    for category in CATEGORIES:
        for key, endpoint in new[category].items():
            if key not in data[category]:
                added[key] = endpoint
                data[category][key] = endpoint
    return added


def handle_deleted_sensors(
    data: dict[str, Any],
    new: Mapping[str, dict[str, Any]],
    unread_uris: Collection[str] = (),
    menu_uris: Collection[str] = (),
) -> tuple[dict[str, dict], dict[str, dict]]:
    """Remove the values the discovery did not find again.

    They also leave the chosen lists. Values whose URI the discovery could not
    read (unread_uris) are kept: they are not known to be gone. So are values
    that are still in the menu (menu_uris), chosen or not: the terminal reports "xxx" for
    some values at times, e.g. the requested power of a buffer that is not
    charging, and the discovery skips them then. Returns
    (unavailable, moved): values gone from the terminal, and values found in
    another category, each with "old_category" (and "new_category" for moved ones).
    """
    unavailable: dict[str, dict] = {}
    moved: dict[str, dict] = {}
    found = {
        _url(endpoint) for category in CATEGORIES for endpoint in new[category].values()
    }
    for category, chosen_key in CATEGORIES.items():
        for key in list(data[category]):
            url = _url(data[category][key])
            if key in new[category] or url in unread_uris:
                continue
            if url in menu_uris and url not in found:
                _LOGGER.info("Kept %s, it has no value at the moment", key)
                continue
            if key in data[chosen_key]:
                data[chosen_key].remove(key)
            # a copy: the stored endpoint must not change
            unavailable[key] = {**data[category][key], "old_category": category}
            del data[category][key]

    for key in list(unavailable):
        for category in CATEGORIES:
            if category != unavailable[key]["old_category"] and key in new[category]:
                moved[key] = {**unavailable.pop(key), "new_category": category}
                break
    return unavailable, moved


def log_sensor_list_changes(
    added: Mapping[str, Any],
    unavailable: Mapping[str, dict],
    moved: Mapping[str, dict],
) -> None:
    """Log the added, removed and moved values."""
    if added:
        _LOGGER.warning(
            "Added %i new sensors:\n%s",
            len(added),
            ",\n".join(
                f"{key} ({value['friendly_name']})" for key, value in added.items()
            ),
        )
    if unavailable:
        _LOGGER.warning(
            "Removed %i unavailable sensors:\n%s",
            len(unavailable),
            ",\n".join(
                f"{key} ({value['friendly_name']})"
                for key, value in unavailable.items()
            ),
        )
    if moved:
        _LOGGER.warning(
            "Moved %i sensor categories:\n%s",
            len(moved),
            ",\n".join(
                f"{key} ({value['friendly_name']}): "
                f"{_CATEGORY_NAMES.get(value['old_category'])} -> "
                f"{_CATEGORY_NAMES.get(value['new_category'])}"
                for key, value in moved.items()
            ),
        )


def update_values_from_discovery(
    data: dict[str, Any], new: Mapping[str, dict[str, Any]]
) -> None:
    """Give every stored value the metadata and value of the discovery."""
    for category in CATEGORIES:
        for key in data[category]:
            if key in new[category]:
                data[category][key] = new[category][key]


def _url(endpoint: Any) -> str | None:
    return endpoint.get("url") if isinstance(endpoint, Mapping) else None


def count_unread(
    data: Mapping[str, Any],
    new: Mapping[str, dict[str, Any]],
    unread_uris: Collection[str],
) -> int:
    """Return the number of stored values which were kept because they were unread."""
    return sum(
        1
        for category in CATEGORIES
        for key, endpoint in data[category].items()
        if key not in new[category] and _url(endpoint) in unread_uris
    )


def _endpoints(config: Mapping[str, Any], key: str) -> dict[str, Any]:
    endpoints = config.get(key)
    # entries migrated from old config versions may hold other types here
    return dict(endpoints) if isinstance(endpoints, dict) else {}


def merge_discovery(
    config: Mapping[str, Any],
    new: dict[str, dict[str, Any]],
    unread_uris: Collection[str] = (),
    menu_uris: Collection[str] = (),
) -> tuple[dict[str, Any], dict[str, int]]:
    """Merge a discovery result into the stored data.

    Returns the new endpoint dicts and chosen lists, and the numbers of added,
    removed and moved values and of the endpoints the discovery could not read
    (unread_uris; their stored values are kept). Values without a value at the
    moment are kept too if they are in menu_uris. config is not changed; new is.
    """
    data: dict[str, Any] = {}
    for category, chosen_key in CATEGORIES.items():
        data[category] = _endpoints(config, category)
        data[chosen_key] = list(config.get(chosen_key) or [])
    chosen_before = {key: set(data[key]) for key in CHOSEN_KEYS}

    verify_pending_sensors(new[PENDING_DICT], new[FLOAT_DICT], data[FLOAT_DICT])
    added = handle_new_sensors(data, new)
    kept = count_unread(data, new, unread_uris)
    if kept:
        _LOGGER.warning(
            "Kept %i stored values which could not be read from the terminal", kept
        )
    unavailable, moved = handle_deleted_sensors(data, new, unread_uris, menu_uris)
    for key, info in moved.items():
        # the old flow preselected them through their registry entries
        if key in chosen_before[CATEGORIES[info["old_category"]]]:
            data[CATEGORIES[info["new_category"]]].append(key)
    added = {key: value for key, value in added.items() if key not in moved}
    log_sensor_list_changes(added, unavailable, moved)
    update_values_from_discovery(data, new)

    data.update(
        clean_selection(
            data, {key: data[key] for key in CHOSEN_KEYS}, is_read_only(config)
        )
    )
    return data, {
        "added": len(added),
        "removed": len(unavailable),
        "moved": len(moved),
        "unread": len(unread_uris),
    }


# ---------------------------------------------------------------------------
# the background task
# ---------------------------------------------------------------------------


def rediscovery_running(hass: HomeAssistant, entry_id: str) -> bool:
    """Return whether a rediscovery of the entry is running."""
    state = hass.data.get(_RUNNING, {}).get(entry_id)
    # a task cancelled before its start never removes itself
    return state is not None and not state["task"].done()


def rediscovery_progress(hass: HomeAssistant, entry_id: str) -> int:
    """Return the progress of a running rediscovery in percent."""
    state = hass.data.get(_RUNNING, {}).get(entry_id)
    return state["progress"] if state else 0


@callback
def async_start_rediscovery(
    hass: HomeAssistant, entry: ConfigEntry, config: dict[str, Any]
) -> bool:
    """Start the rediscovery of an entry; False if one is already running."""
    if rediscovery_running(hass, entry.entry_id):
        return False
    # the rediscovery brings fresh values anyway, and the raw API data are
    # collected again after it; neither should load the terminal meanwhile
    async_cancel_value_refresh(hass, entry.entry_id)
    async_cancel_raw_data_collection(hass, entry.entry_id)
    state: dict[str, Any] = {"progress": 0}
    hass.data.setdefault(_RUNNING, {})[entry.entry_id] = state
    task = entry.async_create_background_task(
        hass,
        _async_rediscover(hass, entry, config, state),
        f"{DOMAIN} rediscovery {entry.entry_id}",
        eager_start=False,
    )
    state["task"] = task
    async_dispatcher_send(
        hass,
        rediscovery_signal(entry.entry_id),
        {"rediscovery": "running", "progress": 0},
    )
    return True


@callback
def async_announce_result(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Send the result of a finished rediscovery (called at the end of setup)."""
    result = hass.data.get(_RESULTS, {}).pop(entry.entry_id, None)
    if result is not None:
        async_dispatcher_send(hass, rediscovery_signal(entry.entry_id), result)


@callback
def _notify_finished(
    hass: HomeAssistant,
    entry: ConfigEntry,
    texts: dict[str, str],
    counts: Mapping[str, int],
) -> None:
    """Show a notification with the result of a rediscovery."""
    message = notification_text(
        texts,
        "rediscovery_finished",
        name=entry.title,
        added=counts["added"],
        moved=counts["moved"],
        removed=counts["removed"],
        unread=counts["unread"],
    )
    if counts["unread"]:
        message += "\n\n" + notification_text(texts, "rediscovery_unread_endpoints")
    _notify(hass, entry, texts, message)


@callback
def _notify(
    hass: HomeAssistant, entry: ConfigEntry, texts: dict[str, str], message: str
) -> None:
    """Show (or replace) the discovery notification of an entry."""
    persistent_notification.async_create(
        hass,
        message,
        title=notification_text(texts, "discovery_title"),
        notification_id=discovery_notification_id(entry.entry_id),
    )


@callback
def _async_remove_stale_timeslot_numbers(
    hass: HomeAssistant,
    entry_id: str,
    writable_endpoints: Mapping[str, ETAEndpoint],
) -> None:
    """Remove old number entries for writable timeslots found by rediscovery."""
    timeslot_ids = {
        unique_id
        for unique_id, endpoint in writable_endpoints.items()
        if endpoint["unit"]
        in (CUSTOM_UNIT_TIMESLOT, CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE)
    }
    if not timeslot_ids:
        return

    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        if (
            entity.platform == DOMAIN
            and entity.domain == Platform.NUMBER
            and entity.unique_id in timeslot_ids
        ):
            registry.async_remove(entity.entity_id)


async def _async_rediscover(
    hass: HomeAssistant,
    entry: ConfigEntry,
    config: dict[str, Any],
    state: dict[str, Any],
) -> None:
    signal = rediscovery_signal(entry.entry_id)

    @callback
    def report(percent: int) -> None:
        state["progress"] = percent
        async_dispatcher_send(
            hass, signal, {"rediscovery": "running", "progress": percent}
        )

    # async_start_rediscovery has sent the 0 %
    throttle = ProgressThrottle(hass, report)
    announce = False

    @callback
    def on_progress(message: str, progress: float | None) -> None:
        _LOGGER.debug("Rediscovery progress: %s", message)
        throttle.update(progress)

    try:
        _LOGGER.info("Starting the rediscovery of %s", entry.title)
        texts = await async_notification_texts(hass)
        try:
            result = await async_discover_endpoints(hass, config, on_progress)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Rediscovery of %s failed", entry.title)
            async_dispatcher_send(hass, signal, {"rediscovery": "failed"})
            _notify(
                hass,
                entry,
                texts,
                notification_text(texts, "rediscovery_failed", name=entry.title),
            )
            return
        finally:
            throttle.close()
        if result.varinfo_fallback:
            _LOGGER.warning(
                "The terminal of %s reports API v1.2, but its varinfo endpoint could "
                "not be read, the rediscovery used the compatibility mode",
                entry.title,
            )
        elif not result.is_new_api:
            _LOGGER.warning(
                "The terminal of %s does not support API v1.2, the rediscovery "
                "used the compatibility mode",
                entry.title,
            )

        current = {**entry.data, **entry.options}
        merged, counts = merge_discovery(
            current, result.dicts, result.unread_uris, tree_uris(result.menu_tree)
        )
        async_remove_deselected_entities(
            hass, entry.entry_id, merged, {key: merged[key] for key in CHOSEN_KEYS}
        )
        # its own store: no reload; drops the stored values, which are older
        try:
            if result.menu_tree:
                await async_save_menu_tree(
                    hass,
                    entry.entry_id,
                    result.menu_tree,
                    last_discovery=result.finished_at,
                )
            else:
                await async_remove_menu_tree(hass, entry.entry_id)
        except Exception:
            _LOGGER.exception("Storing the menu tree of %s failed", entry.title)
        _LOGGER.info(
            "Rediscovery of %s finished: %d added, %d removed, %d moved, %d not read",
            entry.title,
            counts["added"],
            counts["removed"],
            counts["moved"],
            counts["unread"],
        )
        hass.data.setdefault(_RESULTS, {})[entry.entry_id] = {
            "rediscovery": "finished",
            **counts,
        }
        # before the entry update below, which cancels this task
        _notify_finished(hass, entry, texts, counts)
        # the raw data collection afterwards only reads what is missing
        async_keep_discovery_responses(hass, entry.entry_id, result.raw_responses)
        _async_remove_stale_timeslot_numbers(
            hass, entry.entry_id, result.dicts[WRITABLE_DICT]
        )
        # Must be the last statement: the update listener reloads the entry,
        # which cancels this task; the next setup announces the result.
        if not hass.config_entries.async_update_entry(
            entry, options={**entry.options, **merged}
        ):
            # nothing changed, so there is no reload (and no setup that would
            # announce the result and start the raw data collection)
            announce = True
            await async_start_raw_data_collection(hass, entry, config)
    finally:
        running = hass.data.get(_RUNNING, {})
        if running.get(entry.entry_id) is state:
            del running[entry.entry_id]
        if announce:
            # Only now: the editor loads the tree again on "finished" and must
            # not find the rediscovery still running, it would stay locked.
            async_announce_result(hass, entry)
