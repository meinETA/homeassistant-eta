"""Pellet deliveries: detection from the store level and costs (first in, first out).

After a delivery the store level is set at the ETA terminal, so the level jumps
up within an hour. Each jump is a delivery; the user only adds its price. The
costs use the price of the pellets actually burnt: the oldest delivery in the
store is used up first. Pure Python, no Home Assistant.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta

# smallest jump of the store level that counts as a delivery (kg); also at
# least this share of the store size, so topping up a few sacks is no delivery
MIN_DELIVERY_KG = 150.0
MIN_DELIVERY_SHARE = 0.05
# jumps within this time are one delivery (the level is often set in steps)
MERGE_HOURS = 24
# a detected delivery is the same as a known one within this many days
SAME_DAYS = 1


@dataclass
class Delivery:
    """One pellet delivery; price is the total price paid (None: not entered)."""

    id: str
    day: str
    kg: float
    price: float | None = None
    # "detected", "manual" or "ignored" (a detected jump that was no delivery;
    # kept so it is not reported again)
    source: str = "manual"
    # as entered: amount and unit (e.g. 40 srm of wood chips stored as 10000 kg);
    # "kg" holds the amount in the fuel unit of the plant (kg, or rm for log wood)
    unit: str | None = None
    amount: float | None = None

    @property
    def date(self) -> date:
        """Day of the delivery."""
        return date.fromisoformat(self.day)

    @property
    def price_per_kg(self) -> float | None:
        """Price per kg, None without price."""
        return self.price / self.kg if self.price is not None and self.kg > 0 else None

    def as_dict(self) -> dict:
        """Stored form."""
        return asdict(self)


def detect_jumps(
    levels: list[tuple[datetime, float]], store_size: float | None = None
) -> list[tuple[date, float]]:
    """Deliveries (day, kg) from hourly store levels (time, level), oldest first."""
    limit = max(MIN_DELIVERY_KG, MIN_DELIVERY_SHARE * (store_size or 0.0))
    found: list[tuple[datetime, float]] = []
    prev: float | None = None
    for when, level in levels:
        if prev is not None and level - prev > 0:
            rise = level - prev
            if found and when - found[-1][0] <= timedelta(hours=MERGE_HOURS):
                found[-1] = (found[-1][0], found[-1][1] + rise)
            elif rise >= limit / 2:  # a first step of a delivery set in steps
                found.append((when, rise))
        prev = level
    return [(when.date(), round(kg)) for when, kg in found if kg >= limit]


def new_deliveries(
    jumps: list[tuple[date, float]], known: list[Delivery]
) -> list[tuple[date, float]]:
    """Jumps that are no known delivery (none within SAME_DAYS)."""
    return [
        (day, kg)
        for day, kg in jumps
        if not any(abs((d.date - day).days) <= SAME_DAYS for d in known)
    ]


@dataclass
class Costs:
    """Costs per day and what is left in the store."""

    daily: dict[date, float]
    price_per_kg: float | None
    stock_value: float | None
    estimated: bool  # some pellets had no price; the nearest known price was used


def fifo_costs(
    deliveries: list[Delivery],
    daily_kg: dict[date, float],
    start_stock: float = 0.0,
) -> Costs:
    """Cost of every day: the oldest pellets in the store are burnt first.

    start_stock is what was in the store before the first day of daily_kg; it
    and deliveries without price are valued at the nearest known price.
    """
    deliveries = [d for d in deliveries if d.source != "ignored"]
    priced = sorted((d for d in deliveries if d.price_per_kg), key=lambda d: d.date)
    if not priced:
        return Costs({}, None, None, False)

    def nearest_price(day: date) -> float:
        before = [d for d in priced if d.date <= day]
        return (before[-1] if before else priced[0]).price_per_kg or 0.0

    days = sorted(daily_kg)
    first = days[0] if days else min(d.date for d in priced)
    # the stock at the start is priced by a delivery before it, else estimated
    estimated = start_stock > 0 and not any(d.date <= first for d in priced)
    # layers of pellets in the store: [kg left, price per kg]
    layers: list[list[float]] = []
    if start_stock > 0:
        layers.append([start_stock, nearest_price(first)])
    arrivals = sorted((d for d in deliveries if d.date >= first), key=lambda d: d.date)
    out: dict[date, float] = {}
    i = 0
    for day in days:
        while i < len(arrivals) and arrivals[i].date <= day:
            d = arrivals[i]
            if d.price_per_kg is None:
                estimated = True
            layers.append([d.kg, d.price_per_kg or nearest_price(d.date)])
            i += 1
        need, cost = daily_kg[day], 0.0
        while need > 1e-9 and layers:
            take = min(need, layers[0][0])
            cost += take * layers[0][1]
            layers[0][0] -= take
            need -= take
            if layers[0][0] <= 1e-9:
                layers.pop(0)
        if need > 1e-9:  # more burnt than known: price of the last delivery
            cost += need * nearest_price(day)
            estimated = True
        out[day] = cost
    price = layers[0][1] if layers else nearest_price(days[-1] if days else first)
    value = sum(kg * p for kg, p in layers) if layers else 0.0
    return Costs(out, price, value, estimated)
