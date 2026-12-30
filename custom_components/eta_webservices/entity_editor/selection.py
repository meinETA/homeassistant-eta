"""Entity editor data: the tree payload and saving the chosen entities.

The editor works on the existing CHOSEN_* lists of unique_ids. Each value node
of the menu tree carries the unique_id of every entity it can become, per
entity kind:

    sensor  -> FLOAT_DICT    / CHOSEN_FLOAT_SENSORS
    switch  -> SWITCHES_DICT / CHOSEN_SWITCHES
    text    -> TEXT_DICT     / CHOSEN_TEXT_SENSORS
    number  -> WRITABLE_DICT / CHOSEN_WRITABLE_SENSORS
    pending -> PENDING_DICT  / CHOSEN_PENDING_SENSORS
"""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..api import MenuNode  # noqa: TID252
from ..const import (  # noqa: TID252
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNITS,
    FLOAT_DICT,
    PENDING_DICT,
    PRESET_ALL,
    PRESET_RECOMMENDED,
    READ_ONLY,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from ..plant_card.topology import is_role_uri, unused_load_uris  # noqa: TID252
from .menu_tree import prune_tree, stale_urls, tree_uris
from .values import display_value

_LOGGER = logging.getLogger(__name__)

# entity kind in the editor -> (endpoint dict, chosen list), in display order
KINDS: dict[str, tuple[str, str]] = {
    "sensor": (FLOAT_DICT, CHOSEN_FLOAT_SENSORS),
    "switch": (SWITCHES_DICT, CHOSEN_SWITCHES),
    "text": (TEXT_DICT, CHOSEN_TEXT_SENSORS),
    "number": (WRITABLE_DICT, CHOSEN_WRITABLE_SENSORS),
    "pending": (PENDING_DICT, CHOSEN_PENDING_SENSORS),
}
CHOSEN_KEYS = tuple(chosen for _, chosen in KINDS.values())

# chosen lists whose deselected entities are removed from the registry (as the
# options flow always did; pending entities are not part of it)
_REGISTRY_KINDS = ("sensor", "switch", "text", "number")

# units that tell the user nothing next to a value
_HIDDEN_UNITS = {"", *CUSTOM_UNITS}


def _endpoints(config: Mapping[str, Any], dict_key: str) -> dict[str, Any]:
    endpoints = config.get(dict_key)
    # entries migrated from old config versions may hold other types here
    return endpoints if isinstance(endpoints, dict) else {}


def endpoint_index(
    config: Mapping[str, Any], values: Mapping[str, Any] | None = None
) -> dict[str, dict[str, Any]]:
    """Return url -> editor info of all stored endpoints.

    The info holds the entity kinds the value offers, their unique_ids, and the
    unit and value of the last discovery, or the refreshed value from values
    (url -> value) if there is one. "binary" marks a switch that is created as
    a binary sensor (not writable on the terminal).
    """
    index: dict[str, dict[str, Any]] = {}
    for kind, (dict_key, _) in KINDS.items():
        for unique_id, endpoint in _endpoints(config, dict_key).items():
            if not isinstance(endpoint, dict) or not endpoint.get("url"):
                continue
            info = index.setdefault(
                endpoint["url"],
                {
                    "kinds": [],
                    "ids": {},
                    "unit": endpoint.get("unit") or "",
                    "value": endpoint.get("value"),
                },
            )
            if kind in info["ids"]:
                _LOGGER.debug(
                    "%s has two %s entities, the editor shows %s only",
                    endpoint["url"],
                    kind,
                    info["ids"][kind],
                )
                continue
            info["kinds"].append(kind)
            info["ids"][kind] = unique_id
            if kind == "switch":
                # the text of the state (e.g. "Ein") reads better than a number
                info["value"] = endpoint.get("value")
                if not endpoint.get("is_writable", True):
                    info["binary"] = True
    values = values or {}
    for url, info in index.items():
        if info["unit"] in _HIDDEN_UNITS:
            info["unit"] = ""
        info["value"] = display_value(values.get(url, info["value"]))
    return index


def build_editor_tree(
    tree: list[MenuNode], index: Mapping[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return the tree with only the stored values and the groups leading to them.

    Every value node gets its editor info as "ep".
    """

    def attach(nodes: list[dict[str, Any]]) -> None:
        for node in nodes:
            if node["uri"] in index:
                node["ep"] = index[node["uri"]]
            attach(node.get("children", []))

    pruned: list[dict[str, Any]] = prune_tree(tree, set(index))  # type: ignore[assignment]
    attach(pruned)
    return pruned


def selection_revision(config: Mapping[str, Any]) -> str:
    """Return a short fingerprint of the selection and the stored endpoints.

    The editor sends it back on save: a selection changed meanwhile (another
    editor, or a pending sensor promoted to a regular one) is not overwritten.
    """
    state = {
        "chosen": {key: sorted(config.get(key) or []) for key in CHOSEN_KEYS},
        "kinds": {
            dict_key: sorted(_endpoints(config, dict_key))
            for dict_key, _ in KINDS.values()
        },
        "read_only": bool(config.get(READ_ONLY, False)),
    }
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:16]


def editor_payload(
    tree: list[MenuNode],
    config: Mapping[str, Any],
    values: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the answer of the entity_tree command (without the times).

    values (url -> value) are refreshed values shown instead of the stored ones.
    """
    index = endpoint_index(config, values)
    editor_tree = build_editor_tree(tree, index)
    in_tree = tree_uris(editor_tree)  # type: ignore[arg-type]
    unused = unused_load_uris(config)
    return {
        "tree": editor_tree,
        "selection": {key: list(config.get(key) or []) for key in CHOSEN_KEYS},
        "read_only": bool(config.get(READ_ONLY, False)),
        "recommended": sorted(
            url
            for url in index
            if url in in_tree and is_role_uri(url) and url not in unused
        ),
        "stale_count": len(stale_urls(tree, dict(config))),
        "revision": selection_revision(config),
    }


def clean_selection(
    config: Mapping[str, Any], selection: Mapping[str, list[str]], read_only: bool
) -> dict[str, list[str]]:
    """Return the chosen lists to store from what the editor sent.

    Only ids of stored endpoints are kept, read-only mode drops all writable
    entities, and an id is never chosen in two categories.
    """
    cleaned: dict[str, list[str]] = {}
    for dict_key, chosen_key in KINDS.values():
        known = _endpoints(config, dict_key)
        ids = selection.get(chosen_key) or []
        cleaned[chosen_key] = [uid for uid in ids if uid in known]
        if len(cleaned[chosen_key]) != len(ids):
            _LOGGER.debug(
                "Dropped %d unknown ids from %s",
                len(ids) - len(cleaned[chosen_key]),
                chosen_key,
            )
    return _finish_selection(cleaned, read_only)


def preset_selection(
    config: Mapping[str, Any], preset: str, read_only: bool
) -> dict[str, list[str]]:
    """Return the chosen lists of a preset (background discovery of a new entry).

    all: every stored endpoint; recommended: every entity of the values that
    provide a role on the plant card (sensor and number alike, as the editor's
    preset); none: nothing. Read-only mode drops all writable entities.
    """
    chosen: dict[str, list[str]] = {}
    unused = unused_load_uris(config)
    for dict_key, chosen_key in KINDS.values():
        endpoints = _endpoints(config, dict_key)
        if preset == PRESET_ALL:
            chosen[chosen_key] = list(endpoints)
        elif preset == PRESET_RECOMMENDED:
            chosen[chosen_key] = [
                uid
                for uid, endpoint in endpoints.items()
                if isinstance(endpoint, dict)
                and is_role_uri(endpoint.get("url", ""))
                and endpoint["url"] not in unused
            ]
        else:
            chosen[chosen_key] = []
    return _finish_selection(chosen, read_only)


def sanitize_selected_entity_ids(
    selected_float_sensors: list[str],
    selected_switches: list[str],
    selected_text_sensors: list[str],
    selected_writable_sensors: list[str],
    selected_pending_sensors: list[str],
) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    """Ensure selected entity IDs are unique across categories.

    The same unique_id must never be selected in multiple regular sensor
    categories, otherwise HA will reject duplicated entities on setup.
    """
    sanitized_float_sensors = list(dict.fromkeys(selected_float_sensors))
    float_set = set(sanitized_float_sensors)

    sanitized_switches = [
        sensor_id
        for sensor_id in dict.fromkeys(selected_switches)
        if sensor_id not in float_set
    ]
    switch_set = set(sanitized_switches)

    sanitized_text_sensors = [
        sensor_id
        for sensor_id in dict.fromkeys(selected_text_sensors)
        if sensor_id not in float_set and sensor_id not in switch_set
    ]
    text_set = set(sanitized_text_sensors)
    sanitized_pending_sensors = [
        sensor_id
        for sensor_id in dict.fromkeys(selected_pending_sensors)
        if sensor_id not in float_set
        and sensor_id not in switch_set
        and sensor_id not in text_set
    ]
    sanitized_writable_sensors = list(dict.fromkeys(selected_writable_sensors))

    removed_from_switches = len(selected_switches) - len(sanitized_switches)
    removed_from_text_sensors = len(selected_text_sensors) - len(sanitized_text_sensors)
    removed_from_pending_sensors = len(selected_pending_sensors) - len(
        sanitized_pending_sensors
    )
    if (
        removed_from_switches > 0
        or removed_from_text_sensors > 0
        or removed_from_pending_sensors > 0
    ):
        _LOGGER.info(
            "Removed duplicate selected entity IDs across categories: "
            "switches=%d, text_sensors=%d, pending_sensors=%d",
            removed_from_switches,
            removed_from_text_sensors,
            removed_from_pending_sensors,
        )

    return (
        sanitized_float_sensors,
        sanitized_switches,
        sanitized_text_sensors,
        sanitized_writable_sensors,
        sanitized_pending_sensors,
    )


def _finish_selection(
    chosen: dict[str, list[str]], read_only: bool
) -> dict[str, list[str]]:
    """Drop writable entities in read-only mode, keep every id in one category."""
    if read_only:
        chosen[CHOSEN_WRITABLE_SENSORS] = []
    sanitized = sanitize_selected_entity_ids(
        chosen[CHOSEN_FLOAT_SENSORS],
        chosen[CHOSEN_SWITCHES],
        chosen[CHOSEN_TEXT_SENSORS],
        chosen[CHOSEN_WRITABLE_SENSORS],
        chosen[CHOSEN_PENDING_SENSORS],
    )
    return dict(
        zip(
            (
                CHOSEN_FLOAT_SENSORS,
                CHOSEN_SWITCHES,
                CHOSEN_TEXT_SENSORS,
                CHOSEN_WRITABLE_SENSORS,
                CHOSEN_PENDING_SENSORS,
            ),
            sanitized,
            strict=True,
        )
    )


@callback
def async_remove_deselected_entities(
    hass: HomeAssistant,
    entry_id: str,
    config: Mapping[str, Any],
    selection: Mapping[str, list[str]],
) -> int:
    """Remove registered entities that are no longer chosen; return their number.

    An entity goes if its unique_id is in an endpoint dict but not in the
    chosen list of that dict.
    """
    registry = er.async_get(hass)
    checks = [
        (_endpoints(config, KINDS[kind][0]), set(selection.get(KINDS[kind][1]) or []))
        for kind in _REGISTRY_KINDS
    ]
    removed = 0
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        if any(
            entity.unique_id in endpoints and entity.unique_id not in chosen
            for endpoints, chosen in checks
        ):
            registry.async_remove(entity.entity_id)
            removed += 1
    return removed
