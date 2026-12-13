"""Repair flows: enter the price of a detected pellet delivery."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import data_entry_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant

from .analytics import ANALYTICS_DATA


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
        if user_input is not None:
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


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create the fix flow of a repair issue."""
    data = data or {}
    return DeliveryPriceFlow(str(data.get("entry_id")), str(data.get("delivery_id")))
