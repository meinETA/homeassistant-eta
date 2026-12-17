"""Issue IDs and cleanup for ETA config entries."""

from collections.abc import Iterator
import re

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from ..const import DOMAIN  # noqa: TID252

DELIVERY_ISSUE_PREFIX = "delivery_"
LEGACY_MODE_ISSUE_PREFIX = "legacy_mode_"
LEGACY_SCHEME_ISSUE_PREFIX = "legacy_scheme_"
RECOMMENDED_VALUES_ISSUE_PREFIX = "recommended_values_"
RENAME_RESELECT_ISSUE_PREFIX = "rename_reselect_"

_FIXED_PREFIXES = (
    LEGACY_MODE_ISSUE_PREFIX,
    LEGACY_SCHEME_ISSUE_PREFIX,
    RENAME_RESELECT_ISSUE_PREFIX,
)
_SUFFIXED_PREFIXES = (DELIVERY_ISSUE_PREFIX, RECOMMENDED_VALUES_ISSUE_PREFIX)
_ISSUE_SUFFIX = re.compile(r"[0-9a-f]{8}")


def _issue_entry_id(issue_id: str) -> str | None:
    """Find the owner even if Home Assistant has dropped inactive issue data."""
    for prefix in _FIXED_PREFIXES:
        if issue_id.startswith(prefix):
            return issue_id.removeprefix(prefix) or None

    for prefix in _SUFFIXED_PREFIXES:
        if issue_id.startswith(prefix):
            entry_id, _, suffix = issue_id.removeprefix(prefix).rpartition("_")
            if entry_id and _ISSUE_SUFFIX.fullmatch(suffix):
                return entry_id

    return None


@callback
def _async_entry_issues(hass: HomeAssistant) -> Iterator[tuple[str, str]]:
    """Yield issue ID and entry ID from a snapshot that permits deletion."""
    for domain, issue_id in tuple(ir.async_get(hass).issues):
        if domain == DOMAIN and (entry_id := _issue_entry_id(issue_id)) is not None:
            yield issue_id, entry_id


@callback
def async_remove_entry_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Remove issues for a deleted config entry."""
    for issue_id, owner in _async_entry_issues(hass):
        if owner == entry_id:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


@callback
def async_remove_orphaned_issues(hass: HomeAssistant) -> None:
    """Remove issues for entries that were deleted before cleanup was added."""
    entry_ids = {entry.entry_id for entry in hass.config_entries.async_entries(DOMAIN)}
    for issue_id, owner in _async_entry_issues(hass):
        if owner not in entry_ids:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
