"""Tests for the boiler insights (utilisation, combustion while firing, resets)."""

from datetime import date, datetime, timedelta

import pytest

from custom_components.eta_webservices.analytics import boiler

T0 = datetime(2026, 12, 1, 0, 0)


def _hours(values: list[float]) -> list[tuple[datetime, float]]:
    return [(T0 + timedelta(hours=k), v) for k, v in enumerate(values)]


def test_hourly_load_from_counter_skips_gaps_and_resets() -> None:
    """Full-load hours per hour; a gap or a reset gives no value."""
    rows = _hours([0, 1800, 3600, 3600, 0, 900])  # seconds
    rows[5] = (T0 + timedelta(hours=7), 900)  # gap of two hours
    load = boiler.hourly_load(rows, 1 / 3600)
    assert load == {
        T0 + timedelta(hours=1): 0.5,
        T0 + timedelta(hours=2): 0.5,
        T0 + timedelta(hours=3): 0.0,
    }


def test_months_weight_flue_gas_by_load_and_skip_standby() -> None:
    """Flue gas and O2 only over firing hours, weighted by the full-load share."""
    a, b, c = (T0 + timedelta(hours=k) for k in range(3))
    load = {a: 0.6, b: 0.2, c: 0.0}  # c: stand-by, not counted
    flue = {a: 200.0, b: 160.0, c: 40.0}
    o2 = {a: 9.0, b: 12.0, c: 21.0}
    rows = boiler.months(load, flue, o2, {}, {})
    assert rows == [
        {
            "month": "2026-12",
            "load": 26.7,
            "hours": 0.8,
            "flue": None,  # less than one full-load hour of firing
            "o2": None,
            "ignitions": None,
            "electric": None,
            "burn_days": 1,
            "heat": None,
            "share": None,
            "estimated": False,
        }
    ]
    load = {T0 + timedelta(hours=k): 0.5 for k in range(4)}
    flue = dict.fromkeys(load, 200.0)
    rows = boiler.months(
        load, flue, {}, {date(2026, 12, 1): 3.0}, {date(2026, 12, 1): 1.5}
    )
    assert rows[0]["flue"] == 200.0
    assert rows[0]["load"] == 50.0
    assert rows[0]["ignitions"] == 3.0
    assert rows[0]["electric"] == 1.5


def test_last_reset_finds_the_latest_service() -> None:
    """A counter set back marks the day of the service or cleaning."""
    counter = {date(2026, 1, 1) + timedelta(days=k): 800.0 + k for k in range(10)}
    counter[date(2026, 1, 6)] = 2.0
    counter |= {date(2026, 1, 6) + timedelta(days=k): 2.0 + k for k in range(5)}
    assert boiler.last_reset(counter) == date(2026, 1, 6)
    assert boiler.last_reset({date(2026, 1, 1): 1.0, date(2026, 1, 2): 2.0}) is None


def test_counted_hours_include_the_time_without_records() -> None:
    """The entity was disabled for a while: the counter went on."""
    rows = [
        (datetime(2026, 1, 1), 100.0),
        (datetime(2026, 2, 1), 150.0),
        (datetime(2026, 9, 1), 400.0),
        (datetime(2026, 9, 2), 10.0),  # set back
        (datetime(2026, 9, 3), 15.0),
    ]
    assert boiler.counted_hours(rows, 1.0, date(2026, 1, 15)) == 305.0
    assert boiler.counted_hours(rows, 1.0, date(2026, 3, 1)) == 255.0


def test_months_without_records_keep_their_place() -> None:
    """November and February are not neighbours in the chart."""
    load = {datetime(2025, 11, 5, 1): 0.5, datetime(2026, 2, 5, 1): 0.5}
    rows = boiler.months(load, {}, {}, {}, {})
    assert [m["month"] for m in rows] == ["2025-11", "2025-12", "2026-01", "2026-02"]
    assert [m["load"] for m in rows] == [50.0, None, None, 50.0]
    assert boiler.months({}, {}, {}, {}, {}) == []


def test_gaps_are_filled_up_to_the_counter() -> None:
    """The estimate gives the course, the counter after the gap the sum."""
    at = [datetime(2026, 1, 1) + timedelta(hours=k) for k in range(8)]
    # recorded at 2 and 3, then again at 6: one full-load hour in between
    rows = [(at[2], 10.0), (at[3], 10.5), (at[6], 11.5), (at[7], 11.5)]
    load = boiler.hourly_load(rows, 1.0)
    estimate = dict.fromkeys(at, 0.0) | {at[1]: 0.4, at[3]: 0.9, at[4]: 0.5, at[5]: 0.3}
    filled = boiler.fill_gaps(rows, 1.0, load, estimate)
    assert filled[at[1]] == 0.4  # before the first record: as estimated
    assert at[3] not in filled  # measured
    assert filled[at[4]] == pytest.approx(0.625)
    assert filled[at[5]] == pytest.approx(0.375)
    assert boiler.fill_gaps([], 1.0, {}, estimate) == estimate


def test_wood_hours_from_the_heat_meter() -> None:
    """Heat beyond the pellets is log wood; late heat of the pellets is not."""
    at = [datetime(2026, 1, 1) + timedelta(hours=k) for k in range(4)]
    kg = dict(zip(at, [5.0, 0.0, 0.0, 0.0], strict=True))
    late = dict(zip(at, [0.0, 20.0, 0.0, 0.0], strict=True))
    assert sum(boiler.wood_estimate(late, kg, 4.0, 10.0).values()) == 0
    more = dict(zip(at, [0.0, 20.0, 20.0, 0.0], strict=True))
    assert sum(boiler.wood_estimate(more, kg, 4.0, 10.0).values()) == pytest.approx(0.5)


def test_months_mark_estimates_and_split_the_heat() -> None:
    """A month with more than a few estimated hours is marked."""
    load = {datetime(2026, 1, 1, h): 0.1 for h in range(20)}
    heat, total = {date(2026, 1, 1): 30.0}, {date(2026, 1, 1): 40.0}
    hours = sorted(load)
    (row,) = boiler.months(load, {}, {}, {}, {}, heat, total, set(hours[:2]))
    assert (row["burn_days"], row["heat"], row["share"]) == (1, 30.0, 75.0)
    assert row["estimated"] is False
    (row,) = boiler.months(load, {}, {}, {}, {}, heat, {}, set(hours[:3]))
    assert row["estimated"] is True
    assert row["share"] is None


def test_heat_figures_of_the_last_year() -> None:
    """Share of the wood, pellets saved and heat per burning day."""
    today = date(2026, 12, 13)
    days = [today - timedelta(days=k) for k in range(1, 401)]
    heat = dict.fromkeys(days, 30.0)
    total = dict.fromkeys(days, 40.0)
    hours = {d: 3.0 if k % 2 else 0.0 for k, d in enumerate(days)}
    found = boiler.heat_figures(heat, total, hours, 4.0, today)
    assert found["year_heat"] == 30 * 365
    assert found["year_share"] == 75
    assert found["saved_kg"] == round(30 * 365 / 4)
    assert found["year_burn_days"] == 182
    assert found["heat_per_day"] == pytest.approx(60, abs=1)
    assert found["heat_since"] is None
    assert boiler.heat_figures({}, {}, hours, None, today) == {"year_heat": None}
