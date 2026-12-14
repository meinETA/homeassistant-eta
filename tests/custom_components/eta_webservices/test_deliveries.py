"""Tests for pellet deliveries: detection from the store level and FIFO costs."""

from datetime import date, datetime, timedelta

from custom_components.eta_webservices.analytics.deliveries import (
    Delivery,
    detect_jumps,
    fifo_costs,
    new_deliveries,
)

START = datetime(2026, 9, 1)


def _levels(values: list[float]) -> list[tuple[datetime, float]]:
    return [(START + timedelta(hours=h), v) for h, v in enumerate(values)]


def test_detect_jump_as_delivery() -> None:
    """A big rise of the level within an hour is a delivery."""
    levels = _levels([3000, 2995, 2990, 6900, 6895])
    assert detect_jumps(levels, 9000) == [(date(2026, 9, 1), 3910)]


def test_detect_merges_steps_and_ignores_small_rises() -> None:
    """A level set in two steps is one delivery; a few sacks are none."""
    steps = _levels([2000, 4000, 3995, 3990, 6000])
    assert detect_jumps(steps, 9000) == [(date(2026, 9, 1), 4010)]
    sacks = _levels([500, 560, 555])
    assert detect_jumps(sacks, 9000) == []


def test_new_deliveries_skips_known_ones() -> None:
    """A jump next to a known delivery (+-1 day) is no new one."""
    known = [Delivery("a", "2026-09-02", 3900, 1200.0)]
    jumps = [(date(2026, 9, 1), 3910.0), (date(2026, 10, 5), 2000.0)]
    assert new_deliveries(jumps, known) == [(date(2026, 10, 5), 2000.0)]


def test_fifo_burns_the_older_pellets_first() -> None:
    """Old cheap pellets are used up before the new expensive ones."""
    deliveries = [
        Delivery("a", "2026-09-01", 100, 30.0),  # 0.30 per kg
        Delivery("b", "2026-09-02", 100, 50.0),  # 0.50 per kg
    ]
    daily = {date(2026, 9, 1): 60.0, date(2026, 9, 2): 60.0, date(2026, 9, 3): 60.0}
    costs = fifo_costs(deliveries, daily)
    assert round(costs.daily[date(2026, 9, 1)], 2) == 18.0
    assert round(costs.daily[date(2026, 9, 2)], 2) == 22.0  # 40 old + 20 new
    assert round(costs.daily[date(2026, 9, 3)], 2) == 30.0
    assert costs.price_per_kg == 0.5
    assert round(costs.stock_value, 2) == 10.0  # 20 kg left at 0.50
    assert not costs.estimated


def test_fifo_values_unknown_pellets_at_the_nearest_price() -> None:
    """Stock from before and deliveries without price use a known price."""
    deliveries = [
        Delivery("a", "2026-09-02", 100, None),
        Delivery("b", "2026-09-03", 100, 40.0),
    ]
    daily = {date(2026, 9, 1): 10.0, date(2026, 9, 2): 10.0}
    costs = fifo_costs(deliveries, daily, start_stock=10.0)
    assert round(costs.daily[date(2026, 9, 1)], 2) == 4.0
    assert round(costs.daily[date(2026, 9, 2)], 2) == 4.0
    assert costs.estimated


def test_fifo_without_any_price() -> None:
    """No price known at all: no costs."""
    costs = fifo_costs([Delivery("a", "2026-09-01", 100)], {date(2026, 9, 1): 5.0})
    assert costs.daily == {}
    assert costs.price_per_kg is None


def test_fifo_start_stock_priced_by_an_earlier_delivery() -> None:
    """A delivery with price before the history prices the stock at the start."""
    deliveries = [Delivery("a", "2025-05-01", 4000, 1400.0)]  # 0.35 per kg
    costs = fifo_costs(deliveries, {date(2025, 6, 3): 10.0}, start_stock=2000.0)
    assert round(costs.daily[date(2025, 6, 3)], 2) == 3.5
    assert not costs.estimated
