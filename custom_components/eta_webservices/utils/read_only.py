"""Read-only mode: nothing is written to the ETA terminal.

Set in the entity editor (READ_ONLY in the entry options). Then:
- every chosen switch becomes a binary sensor,
- no writable entities (number, time, timeslot sensors) are created or polled,
- every write of the API fails (EtaAPI(read_only=True)).
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import (  # noqa: TID252
    CHOSEN_WRITABLE_SENSORS,
    READ_ONLY,
    SWITCHES_DICT,
    WRITABLE_DICT,
)

_LOGGER = logging.getLogger(__name__)


def is_read_only(config: Mapping[str, Any]) -> bool:
    """Return whether read-only mode is on for a config."""
    return bool(config.get(READ_ONLY))


def apply_read_only(config: dict[str, Any]) -> None:
    """Drop the writable entities from a runtime config in read-only mode.

    Done once on setup: the number, time and sensor platforms then create no
    writable entities, and the coordinators do not poll their values.
    """
    if is_read_only(config):
        config[CHOSEN_WRITABLE_SENSORS] = []


def _endpoints(config: Mapping[str, Any], key: str) -> dict[str, Any]:
    endpoints = config.get(key)
    return endpoints if isinstance(endpoints, dict) else {}


@callback
def async_remove_mode_leftovers(
    hass: HomeAssistant, entry_id: str, config: Mapping[str, Any]
) -> int:
    """Remove registry entries of the other mode; return their number.

    Switching the mode moves a switch to another domain under the same
    unique_id (switch.x <-> binary_sensor.x), and read-only mode drops all
    writable entities. Their old registry entries would stay as orphans.
    """
    registry = er.async_get(hass)
    switches = _endpoints(config, SWITCHES_DICT)
    writable = _endpoints(config, WRITABLE_DICT)
    read_only = is_read_only(config)
    removed = 0
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        uid = entity.unique_id
        if read_only:
            stale = (entity.domain == "switch" and uid in switches) or uid in writable
        else:
            endpoint = switches.get(uid)
            stale = (
                entity.domain == "binary_sensor"
                and isinstance(endpoint, dict)
                and endpoint.get("is_writable", True)
            )
        if stale:
            registry.async_remove(entity.entity_id)
            removed += 1
    if removed:
        _LOGGER.info(
            "Removed %d entities of the %s mode",
            removed,
            "writable" if read_only else "read-only",
        )
    return removed
