"""Tests for the energy signature (change-point regression and forecast)."""

from datetime import date, timedelta
import random

import pytest

from custom_components.eta_webservices.analytics.signature import (
    Signature,
    days_range,
    days_until_empty,
    expected_temperatures,
    fit,
)

TODAY = date(2026, 12, 1)


def _days(n: int, base: float, slope: float, balance: float, noise: float = 0.0):
    """N past days with temperatures from -8 to 24 °C on the given curve."""
    rnd = random.Random(1)
    out = {}
    for k in range(1, n + 1):
        t = -8 + (k * 7.3) % 32
        y = base + slope * max(0.0, balance - t) + rnd.uniform(-noise, noise)
        out[TODAY - timedelta(days=k)] = (t, max(y, 0.0))
    return out


def test_fit_finds_the_curve() -> None:
    """Base load, slope and balance point come back from clean data."""
    sig = fit(_days(120, 2.0, 1.4, 15.0), TODAY)
    assert sig is not None
    assert abs(sig.base - 2.0) < 0.05
    assert abs(sig.slope - 1.4) < 0.05
    assert sig.balance == 15.0
    assert sig.r2 > 0.99


def test_fit_with_noise_and_outliers() -> None:
    """Noise and a few days with the boiler off do not move the curve much."""
    days = _days(200, 2.0, 1.4, 15.0, noise=3.0)
    for k in range(5, 10):  # holidays: boiler off on cold days
        day = TODAY - timedelta(days=k)
        days[day] = (-5.0, 0.0)
    sig = fit(days, TODAY)
    assert sig is not None
    assert abs(sig.slope - 1.4) < 0.15
    assert 13.5 <= sig.balance <= 16.5
    assert sig.r2 > 0.8


def test_no_negative_base_load_without_warm_days() -> None:
    """Recorded in winter only: the curve must not promise too much consumption."""
    rnd = random.Random(5)
    today = date(2026, 2, 1)
    days = {}
    for k in range(60, 0, -1):
        t = rnd.uniform(-8, 10)
        days[today - timedelta(days=k)] = (t, 5 + 2.0 * (14 - t) + rnd.gauss(0, 1))
    found = fit(days, today)
    assert found is not None
    assert found.base >= 0
    # every balance point above 10 degrees fits: the most usual one is taken
    assert found.balance == 15.0
    mean = sum(used for _t, used in days.values()) / len(days)
    assert sum(found.predict(t) for t, _used in days.values()) / len(
        days
    ) == pytest.approx(mean, rel=0.03)


def test_base_load_of_zero_is_fitted() -> None:
    """Less than nothing at the balance point: the line starts at zero there."""
    today = date(2026, 2, 1)
    days = {
        today - timedelta(days=k): (t := k % 20 - 8.0, max(0.0, 2.0 * (9 - t)))
        for k in range(60, 0, -1)
    }
    found = fit(days, today)
    assert found is not None
    assert (found.base, found.balance) == (pytest.approx(0, abs=0.01), 9.0)
    assert found.slope == pytest.approx(2.0, rel=0.01)


def test_fit_needs_enough_heating_days() -> None:
    """Too few days, or only summer days, give no signature."""
    assert fit(_days(10, 2.0, 1.4, 15.0), TODAY) is None
    summer = {TODAY - timedelta(days=k): (20.0 + k % 5, 4.0) for k in range(1, 60)}
    assert fit(summer, TODAY) is None


def test_fit_rejects_unrelated_consumption() -> None:
    """Consumption that does not follow the temperature: no signature."""
    rnd = random.Random(2)
    days = {
        TODAY - timedelta(days=k): (rnd.uniform(-5, 20), rnd.uniform(0, 30))
        for k in range(1, 120)
    }
    assert fit(days, TODAY) is None


def test_fit_ignores_today_and_future() -> None:
    """Only complete past days count."""
    days = _days(60, 2.0, 1.4, 15.0)
    days[TODAY] = (0.0, 500.0)
    sig = fit(days, TODAY)
    assert sig is not None
    assert abs(sig.slope - 1.4) < 0.05


def test_recent_days_weigh_more() -> None:
    """After a change (e.g. insulation) the curve follows the recent days."""
    old = {
        day - timedelta(days=365): v for day, v in _days(150, 2.0, 2.0, 15.0).items()
    }
    sig = fit({**old, **_days(150, 2.0, 1.0, 15.0)}, TODAY)
    assert sig is not None
    assert sig.slope < 1.3


def test_expected_temperatures_last_year_then_month_mean() -> None:
    """Same day last year, else the month mean, else the recent mean."""
    temps = {TODAY - timedelta(days=365): -3.0}
    temps.update({date(2025, 12, d): 1.0 for d in range(5, 20)})
    temps.update({TODAY - timedelta(days=k): 4.0 for k in range(1, 15)})
    out = expected_temperatures(temps, TODAY, 70)
    assert out[0] == -3.0  # 2025-12-01
    december = [1.0] * 15 + [-3.0]
    assert out[10] == 1.0  # 2026-12-11: recorded last year
    assert out[25] == sum(december) / len(december)  # 2026-12-26: month mean
    assert out[45] == 4.0  # January: nothing recorded, recent mean


def test_days_until_empty() -> None:
    """Consumption per day follows the expected temperature."""
    sig = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.9, sd=1.0, days=100)
    # 0 °C: 17 kg per day
    assert days_until_empty(sig, 170.0, [0.0] * 30) == 10
    assert days_until_empty(sig, 0.0, [0.0]) == 0
    assert days_until_empty(sig, 1000.0, [0.0] * 10) is None
    assert days_until_empty(sig, 100.0, [0.0, None]) is None


def test_days_range_around_the_forecast() -> None:
    """The band contains the forecast and widens with the daily scatter."""
    sig = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.9, sd=0.0, days=100)
    temps = [0.0] * 400
    assert days_until_empty(sig, 1700.0, temps) == 100
    early, late = days_range(sig, 1700.0, temps)
    assert early < 100 < late
    assert (early, late) == (91, 112)  # model error only: +-10 %
    noisy = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.9, sd=5.0, days=100)
    wide = days_range(noisy, 1700.0, temps)
    assert wide[0] < early and wide[1] > late
    assert days_range(sig, 0.0, temps) is None
