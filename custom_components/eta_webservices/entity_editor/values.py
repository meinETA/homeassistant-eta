"""Fresh values for the entity editor.

The editor shows each value as it was at the last discovery. If that is older
than EDITOR_VALUES_MAX_AGE, opening the editor fetches all values in the
background (one task per entry, shared by all open editors) and stores them in
the menu-tree store (menu_tree.py), so the entry is not reloaded. The result
goes to the editors through the dispatcher signal of the entry:

    {"refreshing": False, "values": {url: value}, "updated_at": iso}
    {"refreshing": False, "error": True, "updated_at": iso | None}
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from ..api import ENDPOINT_TYPE_FORCED_NUMBER, EtaAPI  # noqa: TID252
from ..const import (  # noqa: TID252
    CUSTOM_UNITS,
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DOMAIN,
    FLOAT_DICT,
    MAX_PARALLEL_REQUESTS,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from .menu_tree import async_save_values

_LOGGER = logging.getLogger(__name__)

# the editor refreshes the shown values if they are older than this
EDITOR_VALUES_MAX_AGE = timedelta(minutes=30)

# hass.data key: entry_id -> running refresh task
_REFRESH_TASKS = f"{DOMAIN}_editor_value_refresh"


def values_signal(entry_id: str) -> str:
    """Return the dispatcher signal with the refresh result of an entry."""
    return f"{DOMAIN}_editor_values_{entry_id}"


def _endpoints(config: Mapping[str, Any], key: str) -> dict[str, Any]:
    endpoints = config.get(key)
    return endpoints if isinstance(endpoints, dict) else {}


def value_request_list(config: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """Return the sensor list for EtaAPI.get_all_data of all stored endpoints.

    Pending sensors are left out: their values are invalid at the moment.
    Text and writable values with a custom unit are read as text.
    """
    sensor_list: dict[str, dict[str, bool]] = {}
    for key in (FLOAT_DICT, SWITCHES_DICT):
        sensor_list.update(
            {
                endpoint["url"]: {
                    "force_number_handling": endpoint.get("endpoint_type")
                    == ENDPOINT_TYPE_FORCED_NUMBER
                }
                for endpoint in _endpoints(config, key).values()
                if isinstance(endpoint, dict) and endpoint.get("url")
            }
        )
    for key in (TEXT_DICT, WRITABLE_DICT):
        sensor_list.update(
            {
                endpoint["url"]: {
                    "force_string_handling": endpoint.get("unit") in CUSTOM_UNITS
                }
                for endpoint in _endpoints(config, key).values()
                if isinstance(endpoint, dict) and endpoint.get("url")
            }
        )
    return sensor_list


def display_value(value: Any) -> Any:
    """Return a value as the editor shows it (44.0 -> 44)."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def display_values(values: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return url -> value as the editor shows them."""
    return {url: display_value(value) for url, value in (values or {}).items()}


def _parse(timestamp: Any) -> datetime | None:
    if not isinstance(timestamp, str):
        return None
    return dt_util.parse_datetime(timestamp)


def values_time(stored: Mapping[str, Any] | None) -> datetime | None:
    """Return the time of the newest values of a stored tree, None if unknown.

    A discovery brings fresh values as well, so its end counts too.
    """
    if not stored:
        return None
    times = [
        parsed
        for parsed in (
            _parse(stored.get("values_updated_at")),
            _parse(stored.get("last_discovery")),
        )
        if parsed is not None
    ]
    return max(times) if times else None


def values_outdated(stored: Mapping[str, Any] | None) -> bool:
    """Return whether the editor should refresh the values."""
    updated = values_time(stored)
    return updated is None or dt_util.utcnow() - updated > EDITOR_VALUES_MAX_AGE


def value_refresh_running(hass: HomeAssistant, entry_id: str) -> bool:
    """Return whether a refresh of the entry's values is running."""
    task = hass.data.get(_REFRESH_TASKS, {}).get(entry_id)
    # a task cancelled before its start never removes itself
    return task is not None and not task.done()


@callback
def async_cancel_value_refresh(hass: HomeAssistant, entry_id: str) -> None:
    """Stop a running refresh of the entry's values (a rediscovery starts)."""
    task = hass.data.get(_REFRESH_TASKS, {}).pop(entry_id, None)
    if task is None or task.done():
        return
    task.cancel()
    async_dispatcher_send(hass, values_signal(entry_id), {"refreshing": False})


@callback
def async_start_value_refresh(
    hass: HomeAssistant,
    entry: ConfigEntry,
    config: Mapping[str, Any],
    stored: Mapping[str, Any] | None,
) -> None:
    """Start refreshing the values of an entry, unless that is already running.

    The task belongs to the entry (cancelled on unload) and keeps running when
    the editor is closed; the next opening then finds fresh values.
    """
    tasks: dict[str, asyncio.Task] = hass.data.setdefault(_REFRESH_TASKS, {})
    if value_refresh_running(hass, entry.entry_id):
        return
    old_time = values_time(stored)
    task = entry.async_create_background_task(
        hass,
        _async_refresh_values(
            hass, entry, config, old_time.isoformat() if old_time else None
        ),
        f"{DOMAIN} editor value refresh {entry.entry_id}",
    )
    # an eager task may already be finished here
    if not task.done():
        tasks[entry.entry_id] = task


async def _async_refresh_values(
    hass: HomeAssistant,
    entry: ConfigEntry,
    config: Mapping[str, Any],
    old_time: str | None,
) -> None:
    """Fetch all values, store them and send the result to the editors."""
    try:
        sensor_list = value_request_list(config)
        eta_client = EtaAPI(
            async_get_clientsession(hass),
            config[CONF_HOST],
            config[CONF_PORT],
            max_concurrent_requests=config.get(
                MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS
            ),
            # shared with the coordinators: no more parallel requests than usual
            request_semaphore=config.get(REQUEST_SEMAPHORE),
        )
        result: dict[str, Any] = {"refreshing": False, "updated_at": old_time}
        try:
            values = await eta_client.get_all_data(sensor_list)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.debug(
                "Refreshing the values of %s failed", entry.title, exc_info=True
            )
            values = {}
        if sensor_list and not values:
            # get_all_data skips every failed value: nothing at all = offline
            _LOGGER.info("Could not refresh the values of %s", entry.title)
            result["error"] = True
        else:
            updated_at = dt_util.utcnow().isoformat()
            await async_save_values(hass, entry.entry_id, values, updated_at)
            _LOGGER.debug(
                "Refreshed %d of %d values of %s",
                len(values),
                len(sensor_list),
                entry.title,
            )
            result.update(values=display_values(values), updated_at=updated_at)
        async_dispatcher_send(hass, values_signal(entry.entry_id), result)
    finally:
        tasks = hass.data.get(_REFRESH_TASKS, {})
        if tasks.get(entry.entry_id) is asyncio.current_task():
            del tasks[entry.entry_id]
