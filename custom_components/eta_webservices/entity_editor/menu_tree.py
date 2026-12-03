"""Menu tree of an entry, its last discovery time and refreshed values.

All are kept in the Home Assistant store (one file per entry) instead of the
config entry, so writing them never reloads the integration:

    {"tree": [MenuNode, ...], "built_at": iso, "last_discovery": iso | None,
     "values": {url: value}, "values_updated_at": iso}

"built_at" is the time the menu was read. "last_discovery" is the end of the
last sensor discovery; it is None if the tree was built later on its own (first
start after an update), because the date of the stored endpoint data is unknown.

"values" are newer than the values in the endpoint dicts of the config entry
and shown instead of them (see values.py). Storing a new tree drops them: after
a discovery, the config values are the newer ones.

The endpoint dicts in the config entry are not touched. If the terminal changed
since the last discovery, the tree may no longer fit them: stale_urls() lists
the stored values that are missing in the tree.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ..api import EtaAPI, MenuNode  # noqa: TID252
from ..const import (  # noqa: TID252
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DOMAIN,
    FLOAT_DICT,
    MAX_PARALLEL_REQUESTS,
    PENDING_DICT,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1

# config keys of the endpoint dicts (unique_id -> ETAEndpoint)
ENDPOINT_DICT_KEYS = (FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT, PENDING_DICT)


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.menu_tree_{entry_id}")


async def async_load_menu_tree(
    hass: HomeAssistant, entry_id: str
) -> dict[str, Any] | None:
    """Return the stored tree data of an entry, None if there is no tree yet."""
    data = await _store(hass, entry_id).async_load()
    if not data or not data.get("tree"):
        return None
    return data


async def async_save_menu_tree(
    hass: HomeAssistant,
    entry_id: str,
    tree: list[MenuNode],
    last_discovery: str | None,
) -> None:
    """Store the menu tree of an entry and the time of its last discovery."""
    await _store(hass, entry_id).async_save(
        {
            "tree": tree,
            "built_at": dt_util.utcnow().isoformat(),
            "last_discovery": last_discovery,
        }
    )


async def async_save_values(
    hass: HomeAssistant, entry_id: str, values: dict[str, Any], updated_at: str
) -> None:
    """Store refreshed values next to the tree of an entry.

    The values are merged into the stored ones, so a value that failed to load
    keeps its last state. Nothing is stored if the entry has no tree.
    """
    store = _store(hass, entry_id)
    data = await store.async_load()
    if not data or not data.get("tree"):
        return
    await store.async_save(
        {
            **data,
            "values": {**(data.get("values") or {}), **values},
            "values_updated_at": updated_at,
        }
    )


async def async_remove_menu_tree(hass: HomeAssistant, entry_id: str) -> None:
    """Delete the stored tree of an entry."""
    await _store(hass, entry_id).async_remove()


def tree_uris(tree: list[MenuNode]) -> set[str]:
    """Return the URIs of all nodes of a tree."""
    uris: set[str] = set()
    stack = list(tree)
    while stack:
        node = stack.pop()
        uris.add(node["uri"])
        stack.extend(node.get("children", []))
    return uris


def stored_urls(config: dict[str, Any]) -> set[str]:
    """Return the URLs of all endpoints stored in the config."""
    urls: set[str] = set()
    for key in ENDPOINT_DICT_KEYS:
        endpoints = config.get(key)
        # entries migrated from old config versions may hold other types here
        if not isinstance(endpoints, dict):
            continue
        for endpoint in endpoints.values():
            if isinstance(endpoint, dict) and endpoint.get("url"):
                urls.add(endpoint["url"])
    return urls


def stale_urls(tree: list[MenuNode], config: dict[str, Any]) -> set[str]:
    """Return the stored endpoint URLs that are missing in the tree.

    Not empty means the terminal changed since the last discovery and the
    stored data are outdated. Nodes that are only in the tree do not count:
    the discovery skips some nodes on purpose (e.g. invalid values).
    """
    return stored_urls(config) - tree_uris(tree)


def prune_tree(tree: list[MenuNode], urls: set[str]) -> list[MenuNode]:
    """Return a copy of the tree with only the nodes that lead to one of the URLs.

    A node is kept if its own URI is one of the URLs or if a node below it is.
    """

    def prune(node: MenuNode) -> MenuNode | None:
        children = [
            kept
            for kept in (prune(child) for child in node.get("children", []))
            if kept is not None
        ]
        if not children and node["uri"] not in urls:
            return None
        pruned = MenuNode(uri=node["uri"], name=node["name"])
        if children:
            pruned["children"] = children
        return pruned

    return [kept for kept in (prune(fub) for fub in tree) if kept is not None]


async def async_ensure_menu_tree(
    hass: HomeAssistant, entry: ConfigEntry, config: dict[str, Any]
) -> None:
    """Build the tree of an entry once if it has none yet.

    Runs in the background on setup, for entries whose endpoints were
    discovered before the tree was stored. Failures are retried on the next
    setup.
    """
    if await async_load_menu_tree(hass, entry.entry_id) is not None:
        return
    eta_client = EtaAPI(
        async_get_clientsession(hass),
        config[CONF_HOST],
        config[CONF_PORT],
        max_concurrent_requests=config.get(
            MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS
        ),
        request_semaphore=config.get(REQUEST_SEMAPHORE),
    )
    try:
        tree = await eta_client.get_menu_tree()
    except asyncio.CancelledError:
        raise
    except Exception:
        _LOGGER.debug(
            "Reading the menu tree for %s failed, retrying on the next setup",
            entry.title,
            exc_info=True,
        )
        return
    if not tree:
        return
    await async_save_menu_tree(hass, entry.entry_id, tree, last_discovery=None)
    _LOGGER.info("Stored the menu tree of %s", entry.title)
