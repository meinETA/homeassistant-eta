"""Repair flows of the ETA integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .utils.legacy_mode import ISSUES_URL, async_disable_legacy_mode, discovery_busy


class LegacyModeRepairFlow(RepairsFlow):
    """Back up the config of an entry and switch the legacy API mode off."""

    def __init__(self, entry_id: str) -> None:
        """Initialize the flow for one config entry."""
        self._entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Start with the confirmation."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Explain the steps; on submit back up the config and unset the flag."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        if discovery_busy(self.hass, entry):
            # the reload would cancel the running discovery
            return self.async_abort(reason="discovery_running")
        if user_input is not None:
            await async_disable_legacy_mode(self.hass, entry)
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={"title": entry.title, "issues_url": ISSUES_URL},
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create the fix flow of an issue; only the legacy-mode issue has one."""
    return LegacyModeRepairFlow(str((data or {})["entry_id"]))
