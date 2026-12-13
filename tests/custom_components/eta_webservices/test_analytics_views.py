"""Tests for the views of the analytics (sensor values and card data)."""

from datetime import date, timedelta

from custom_components.eta_webservices.analytics import views
from custom_components.eta_webservices.analytics.deliveries import Costs, Delivery
from custom_components.eta_webservices.analytics.signature import Signature

SIG = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.9, sd=2.0, days=300)


def _month(year: int, month: int, per_day: float) -> dict[date, float]:
    first = date(year, month, 1)
    return {first + timedelta(days=k): per_day for k in range(30)}


def test_months_with_signature_temperature_and_last_year() -> None:
    """Per month: use, use by the signature, mean temperature, last year."""
    daily = _month(2025, 11, 10.0) | _month(2026, 11, 12.0)
    temps = dict.fromkeys(daily, 5.0)  # 2 + 10 = 12 kg per day by the signature
    rows = views.months(daily, SIG, temps, {})
    nov = rows[-1]
    assert nov["month"] == "2026-11"
    assert nov["used"] == 360.0
    assert nov["expected"] == 360.0
    assert nov["temp"] == 5.0
    assert nov["prev_used"] == 300.0


def test_cost_values_and_average_price() -> None:
    """Costs of month and year, price weighted by amount, store value."""
    costs = Costs({date(2026, 12, 1): 10.0, date(2026, 11, 1): 5.0}, 0.3, 900.0, False)
    deliveries = [
        Delivery("a", "2026-01-01", 1000, 300.0),
        Delivery("b", "2026-07-01", 3000, 1200.0),
    ]
    out = views.cost_values(costs, deliveries, date(2026, 12, 12))
    assert out == {
        "cost_month": 10.0,
        "cost_year": 15.0,
        "price_avg": 0.375,
        "stock_value": 900,
    }


def test_extra_values_last_delivery_month_and_deviation() -> None:
    """Last delivery with details, use this month, deviation of the last full month."""
    today = date(2026, 12, 12)
    daily = {date(2026, 12, d): 20.0 for d in range(1, 12)}
    rows = [
        {"month": "2026-11", "used": 440.0, "expected": 400.0, "days": 30, "temp": 3.0}
    ]
    deliveries = [Delivery("a", "2026-07-21", 3800, 1200.0, "detected")]
    out = views.extra_values(
        today,
        daily,
        5.0,
        deliveries,
        rows,
        {"early": "2028-01-24", "late": "2028-04-29"},
        True,
    )
    assert out["last_delivery"] == date(2026, 7, 21)
    assert out["used_month"] == 225.0
    assert out["signature_deviation"] == 10
    assert out["_attrs"]["last_delivery"]["price_per_t"] == 315.79
    assert out["_attrs"]["silo_date"] == {
        "earliest": "2028-01-24",
        "latest": "2028-04-29",
    }


def test_status_collecting_with_ready_date() -> None:
    """Too few days in the heating season: the expected day it is ready."""
    out = views.status(
        {"missing": [], "no_source": False},
        {"days": 9, "heating_days": 7, "season": True},
        False,
        date(2026, 12, 12),
    )
    assert out["state"] == "collecting"
    assert out["ready"] == "2026-12-24"  # 21 - 9 = 12 days


def test_status_missing_and_ready() -> None:
    """Missing inputs come first; a learned signature is ready."""
    missing = {"missing": [{"role": "outside", "name": "x"}], "no_source": False}
    assert views.status(missing, {}, False, date(2026, 12, 12))["state"] == "missing"
    assert views.status(missing, {}, True, date(2026, 12, 12))["state"] == "ready"


def test_days_rows_with_expected_value_and_ignitions() -> None:
    """Every full day: [day, use, expected from the signature, temperature, ignitions]."""
    today = date(2026, 12, 13)
    used = {today - timedelta(days=k): 10.0 + k for k in range(3)}
    temps = dict.fromkeys(used, 5.0)  # 2 + 10 = 12 by the signature
    ignitions = {today - timedelta(days=1): 4.0, today - timedelta(days=5): 3.0}
    rows = views.days(used, SIG, temps, ignitions, today)
    assert rows == [
        ["2026-12-08", None, None, None, 3.0],
        ["2026-12-11", 12.0, 12.0, 5.0, None],
        ["2026-12-12", 11.0, 12.0, 5.0, 4.0],
    ]  # today is not complete yet


def test_days_without_signature_or_temperature() -> None:
    """Without a signature there is no expected value."""
    today = date(2026, 12, 13)
    rows = views.days({today - timedelta(days=2): 5.0}, None, {}, {}, today)
    assert rows == [["2026-12-11", 5.0, None, None, None]]
