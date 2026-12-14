"""Repair flows: delivery price, recommended values, legacy API mode."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import data_entry_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant

from .analytics import ANALYTICS_DATA
from .const import BACKGROUND_DISCOVERY
from .entity_editor.rediscovery import rediscovery_running
from .recommended import async_apply, async_dismissed, describe, missing_recommended
from .utils.legacy_mode import ISSUES_URL, async_disable_legacy_mode, discovery_busy


class DeliveryPriceFlow(RepairsFlow):
    """Ask for the price of a delivery; or say it was none."""

    def __init__(self, entry_id: str, delivery_id: str) -> None:
        """Flow for one delivery."""
        self.entry_id = entry_id
        self.delivery_id = delivery_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> data_entry_flow.FlowResult:
        """Price, amount, or no delivery."""
        coordinator = self.hass.data.get(ANALYTICS_DATA, {}).get(self.entry_id)
        store = coordinator.deliveries if coordinator else None
        delivery = store.get(self.delivery_id) if store else None
        if store is None or delivery is None:
            return self.async_abort(reason="delivery_gone")
        # the first call carries the issue data, not an answer of the form
        if user_input is not None and "is_delivery" in user_input:
            if not user_input["is_delivery"]:
                await store.async_dismiss(delivery.id)
            else:
                kg = float(user_input["kg"])
                same = kg == delivery.kg  # keep e.g. the srm entered in the card
                await store.async_set(
                    delivery.id,
                    delivery.day,
                    kg,
                    user_input.get("price"),
                    delivery.source,
                    delivery.unit if same else None,
                    delivery.amount if same else None,
                )
            await coordinator.async_request_refresh()
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional("price"): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Required("kg", default=delivery.kg): vol.All(
                        vol.Coerce(float), vol.Range(min=0.1)
                    ),
                    vol.Required("is_delivery", default=True): bool,
                }
            ),
            description_placeholders={"day": delivery.day, "kg": f"{delivery.kg:.0f}"},
        )


class RecommendedValuesFlow(RepairsFlow):
    """Select the recommended values that are missing, or decline them."""

    def __init__(self, entry_id: str) -> None:
        """Flow for one config entry."""
        self.entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> data_entry_flow.FlowResult:
        """List the values by device; one tick selects them all."""
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None:
            return self.async_abort(reason="entry_gone")
        if entry.data.get(BACKGROUND_DISCOVERY) or rediscovery_running(
            self.hass, self.entry_id
        ):
            return self.async_abort(reason="discovery_running")
        # the first call carries the issue data, not an answer of the form
        if user_input is not None and "select" in user_input:
            await async_apply(self.hass, entry, user_input["select"])
            return self.async_create_entry(data={})
        config = {**entry.data, **entry.options}
        missing = missing_recommended(
            config, await async_dismissed(self.hass, self.entry_id)
        )
        count, names = describe(config, missing)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required("select", default=True): bool}),
            description_placeholders={"count": str(count), "list": names},
        )


class LegacyModeRepairFlow(RepairsFlow):
    """Back up the config of an entry and switch the legacy API mode off."""

    def __init__(self, entry_id: str) -> None:
        """Initialize the flow for one config entry."""
        self._entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> data_entry_flow.FlowResult:
        """Start with the confirmation."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> data_entry_flow.FlowResult:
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
    """Create the fix flow of a repair issue."""
    data = data or {}
    if data.get("kind") == "recommended":
        return RecommendedValuesFlow(str(data.get("entry_id")))
    if "delivery_id" in data:
        return DeliveryPriceFlow(
            str(data.get("entry_id")), str(data.get("delivery_id"))
        )
    # the legacy-mode issue carries only the entry
    return LegacyModeRepairFlow(str(data["entry_id"]))
