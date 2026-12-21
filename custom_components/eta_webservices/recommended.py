"""Repair: recommended values (plant card and analytics) that are not selected.

"Recommended" is the same set the entity editor offers: every value that gives
a role on the plant card or in the analytics. After an update with new roles,
or when the user picked only some values, a repair offers to select the rest
with one click. Values the user declines are remembered and not offered again;
new ones raise the repair again.
"""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .const import (
    BACKGROUND_DISCOVERY,
    DOMAIN,
    FLOAT_DICT,
    PENDING_DICT,
    PRESET_RECOMMENDED,
    READ_ONLY,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from .entity_editor.selection import CHOSEN_KEYS, clean_selection, preset_selection
from .utils.issues import RECOMMENDED_VALUES_ISSUE_PREFIX as ISSUE_PREFIX

_STORE_VERSION = 1
_DICTS = (FLOAT_DICT, WRITABLE_DICT, SWITCHES_DICT, TEXT_DICT, PENDING_DICT)
# names listed in the repair, at most
_LIST_MAX = 8


def missing_recommended(
    config: Mapping[str, Any], dismissed: set[str]
) -> dict[str, list[str]]:
    """Return chosen list -> recommended unique_ids that are not selected."""
    recommended = preset_selection(
        config, PRESET_RECOMMENDED, bool(config.get(READ_ONLY, False))
    )
    chosen = {uid for key in CHOSEN_KEYS for uid in config.get(key) or []}
    out: dict[str, list[str]] = {}
    for key, ids in recommended.items():
        new = [uid for uid in ids if uid not in chosen and uid not in dismissed]
        if new:
            out[key] = new
    return out


def describe(
    config: Mapping[str, Any], missing: Mapping[str, list[str]]
) -> tuple[int, str]:
    """Number of values (one per terminal value) and a short list by device."""
    names: dict[str, str] = {}  # url -> name
    for dict_key in _DICTS:
        endpoints = config.get(dict_key) or {}
        for ids in missing.values():
            for uid in ids:
                endpoint = endpoints.get(uid)
                if isinstance(endpoint, dict) and endpoint.get("url"):
                    names.setdefault(
                        endpoint["url"], endpoint.get("friendly_name") or uid
                    )
    groups: dict[str, int] = {}
    for name in names.values():
        device = name.split(" > ")[0]
        groups[device] = groups.get(device, 0) + 1
    lines = [f"- {device}: {count}" for device, count in sorted(groups.items())]
    if len(lines) > _LIST_MAX:
        lines = [*lines[:_LIST_MAX], "- …"]
    return len(names), "\n".join(lines)


def _store(hass: HomeAssistant, entry_id: str) -> Store[list[str]]:
    return Store(hass, _STORE_VERSION, f"{DOMAIN}.recommended_dismissed.{entry_id}")


async def async_dismissed(hass: HomeAssistant, entry_id: str) -> set[str]:
    """Unique_ids the user chose not to select."""
    return set(await _store(hass, entry_id).async_load() or [])


async def async_check_recommended(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Raise, update or remove the repair of one entry."""
    config = {**entry.data, **entry.options}
    missing = (
        {}
        if entry.data.get(BACKGROUND_DISCOVERY)
        else missing_recommended(config, await async_dismissed(hass, entry.entry_id))
    )
    if hass.config_entries.async_get_entry(entry.entry_id) is not entry:
        return

    # a new set of values gets a new issue: an ignored one stays ignored
    digest = hashlib.sha1(
        ",".join(sorted(uid for ids in missing.values() for uid in ids)).encode()
    ).hexdigest()[:8]
    current = f"{ISSUE_PREFIX}{entry.entry_id}_{digest}" if missing else None
    registry = ir.async_get(hass)
    for domain, issue_id in list(registry.issues):
        if (
            domain == DOMAIN
            and issue_id.startswith(f"{ISSUE_PREFIX}{entry.entry_id}_")
            and issue_id != current
        ):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
    if current is None:
        return
    count, _names = describe(config, missing)
    ir.async_create_issue(
        hass,
        DOMAIN,
        current,
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="recommended_values",
        translation_placeholders={"count": str(count), "name": entry.title},
        data={"entry_id": entry.entry_id, "kind": "recommended"},
    )


async def async_apply(hass: HomeAssistant, entry: ConfigEntry, select: bool) -> None:
    """Select the missing values (the entry reloads), or remember them as declined."""
    config = {**entry.data, **entry.options}
    store = _store(hass, entry.entry_id)
    dismissed = set(await store.async_load() or [])
    missing = missing_recommended(config, dismissed)
    if not select:
        dismissed |= {uid for ids in missing.values() for uid in ids}
        await store.async_save(sorted(dismissed))
        await async_check_recommended(hass, entry)
        return
    merged = {
        key: [*(config.get(key) or []), *missing.get(key, [])] for key in CHOSEN_KEYS
    }
    selection = clean_selection(config, merged, bool(config.get(READ_ONLY, False)))
    if any(selection[key] != list(config.get(key) or []) for key in CHOSEN_KEYS):
        # the update listener reloads the entry; the check after setup clears the issue
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, **selection}
        )
