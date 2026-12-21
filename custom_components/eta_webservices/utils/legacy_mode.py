"""Migration away from the deprecated legacy API mode (FORCE_LEGACY_MODE).

An entry with the flag set gets a fixable repair issue. The repair flow first
backs up the config of the entry (data + options) in its own store, then
switches the flag off, which reloads the entry. The user then searches the
terminal again in the entity editor. If entities are missing, the options
offer to restore the backup (which sets the flag again) or to delete it.
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ..const import BACKGROUND_DISCOVERY, DOMAIN, FORCE_LEGACY_MODE  # noqa: TID252
from ..entity_editor.rediscovery import rediscovery_running  # noqa: TID252
from .issues import LEGACY_MODE_ISSUE_PREFIX

STORAGE_VERSION = 1
ISSUE_TRANSLATION_KEY = "legacy_mode_deprecated"
ISSUES_URL = "https://github.com/meinETA/homeassistant-eta/issues"

_LOGGER = logging.getLogger(__name__)


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.legacy_mode_backup_{entry_id}")


def legacy_mode_issue_id(entry_id: str) -> str:
    """Return the id of the repair issue of an entry."""
    return f"{LEGACY_MODE_ISSUE_PREFIX}{entry_id}"


def is_legacy_mode(config: Mapping[str, Any]) -> bool:
    """Return whether the legacy API mode is forced in a (merged) config."""
    return bool(config.get(FORCE_LEGACY_MODE))


def discovery_busy(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether a discovery or rediscovery of the entry is running.

    Changing the entry then would reload it and cancel the discovery.
    """
    return bool(entry.data.get(BACKGROUND_DISCOVERY)) or rediscovery_running(
        hass, entry.entry_id
    )


async def async_load_backup(
    hass: HomeAssistant, entry_id: str
) -> dict[str, Any] | None:
    """Return the backup of an entry, None if there is none."""
    return await _store(hass, entry_id).async_load()


async def async_remove_backup(hass: HomeAssistant, entry_id: str) -> None:
    """Delete the backup of an entry."""
    await _store(hass, entry_id).async_remove()


async def async_disable_legacy_mode(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Back up the config of the entry, then switch the legacy API mode off.

    An older backup is overwritten. The flag is switched off in the data and,
    if it was copied there, in the options; the update reloads the entry.
    """
    await _store(hass, entry.entry_id).async_save(
        {
            "created_at": dt_util.utcnow().isoformat(),
            "version": entry.version,
            "minor_version": entry.minor_version,
            "data": dict(entry.data),
            "options": dict(entry.options),
        }
    )
    options = dict(entry.options)
    if FORCE_LEGACY_MODE in options:
        options[FORCE_LEGACY_MODE] = False
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, FORCE_LEGACY_MODE: False}, options=options
    )
    _LOGGER.info("Switched the legacy API mode off for %s", entry.title)


async def async_restore_backup(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any] | None:
    """Put the backed-up config back and delete the backup.

    Returns the restored options, None without a backup. The stored version is
    restored too, so an older backup is migrated on the reload.
    """
    backup = await async_load_backup(hass, entry.entry_id)
    if backup is None:
        return None
    options = dict(backup["options"])
    hass.config_entries.async_update_entry(
        entry,
        data=dict(backup["data"]),
        options=options,
        version=backup["version"],
        minor_version=backup["minor_version"],
    )
    await async_remove_backup(hass, entry.entry_id)
    _LOGGER.info("Restored the legacy-mode backup of %s", entry.title)
    return options


@callback
def async_sync_legacy_mode_issue(
    hass: HomeAssistant, entry: ConfigEntry, config: Mapping[str, Any]
) -> None:
    """Raise the repair issue while the legacy API mode is forced, else clear it."""
    issue_id = legacy_mode_issue_id(entry.entry_id)
    if not is_legacy_mode(config):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        data={"entry_id": entry.entry_id},
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_TRANSLATION_KEY,
        translation_placeholders={"title": entry.title, "issues_url": ISSUES_URL},
    )
