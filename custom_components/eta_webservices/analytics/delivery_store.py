"""Stored pellet deliveries of a config entry and the repair asking for a price."""

from __future__ import annotations

from datetime import date, timedelta
import uuid

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from ..const import DOMAIN  # noqa: TID252
from ..utils.issues import DELIVERY_ISSUE_PREFIX  # noqa: TID252
from .deliveries import Delivery

# detected deliveries younger than this ask for their price as a repair; older
# ones (found in the history on the first run) are only listed on the card
ASK_DAYS = 60


def issue_id(entry_id: str, delivery_id: str) -> str:
    """Repair issue of a delivery without price."""
    return f"{DELIVERY_ISSUE_PREFIX}{entry_id}_{delivery_id}"


class DeliveryStore:
    """Deliveries of one config entry, kept in .storage."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Set up the store of one entry."""
        self.hass = hass
        self.entry_id = entry_id
        self._store: Store[dict] = Store(hass, 1, f"{DOMAIN}.deliveries.{entry_id}")
        self.items: list[Delivery] = []
        self.loaded = False

    async def async_load(self) -> None:
        """Load the stored deliveries once."""
        if self.loaded:
            return
        data = await self._store.async_load() or {}
        self.items = [Delivery(**d) for d in data.get("deliveries", [])]
        self.loaded = True

    async def async_save(self) -> None:
        """Write the deliveries."""
        self.items.sort(key=lambda d: d.day)
        await self._store.async_save({"deliveries": [d.as_dict() for d in self.items]})

    def get(self, delivery_id: str) -> Delivery | None:
        """Delivery by id."""
        return next((d for d in self.items if d.id == delivery_id), None)

    @property
    def active(self) -> list[Delivery]:
        """Deliveries that count (not dismissed jumps)."""
        return [d for d in self.items if d.source != "ignored"]

    async def async_add_detected(
        self, found: list[tuple[date, float]], today: date
    ) -> None:
        """Store newly detected deliveries; recent ones ask for their price."""
        if not found:
            return
        for day, kg in found:
            delivery = Delivery(
                uuid.uuid4().hex[:8], day.isoformat(), kg, None, "detected"
            )
            self.items.append(delivery)
            if today - day <= timedelta(days=ASK_DAYS):
                self.ask_price(delivery)
        await self.async_save()

    def ask_price(self, delivery: Delivery) -> None:
        """Create the repair asking for the price of a delivery."""
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.domain != DOMAIN:
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id(self.entry_id, delivery.id),
            is_fixable=True,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="delivery_price",
            translation_placeholders={"day": delivery.day, "kg": f"{delivery.kg:.0f}"},
            data={"entry_id": self.entry_id, "delivery_id": delivery.id},
        )

    async def async_set(
        self,
        delivery_id: str | None,
        day: str,
        kg: float,
        price: float | None,
        source: str = "manual",
        unit: str | None = None,
        amount: float | None = None,
    ) -> Delivery:
        """Add a delivery or change one (price, amount, day, unit as entered)."""
        delivery = self.get(delivery_id) if delivery_id else None
        if delivery is None:
            delivery = Delivery(
                uuid.uuid4().hex[:8], day, kg, price, source, unit, amount
            )
            self.items.append(delivery)
        else:
            delivery.day, delivery.kg, delivery.price = day, kg, price
            delivery.unit, delivery.amount = unit, amount
            if delivery.source == "ignored":
                delivery.source = "detected"
        if price is not None:
            ir.async_delete_issue(
                self.hass, DOMAIN, issue_id(self.entry_id, delivery.id)
            )
        await self.async_save()
        return delivery

    async def async_dismiss(self, delivery_id: str) -> None:
        """A detected jump was no delivery: keep it ignored, a manual one is removed."""
        delivery = self.get(delivery_id)
        if delivery is None:
            return
        if delivery.source == "manual":
            self.items.remove(delivery)
        else:
            delivery.source = "ignored"
        ir.async_delete_issue(self.hass, DOMAIN, issue_id(self.entry_id, delivery_id))
        await self.async_save()
