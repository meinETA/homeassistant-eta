"""Tests for the computed values (ash box, pellet consumption, forecasts)."""

from datetime import date, datetime, timedelta

import pytest

from custom_components.eta_webservices.analytics import (
    compute,
    daily_consumption,
    find_sources,
    forecast_days,
    missing_sources,
    outside_candidates,
    terminal_language,
)
from custom_components.eta_webservices.analytics.history import History
from custom_components.eta_webservices.analytics.signature import Signature
from homeassistant.util import dt as dt_util

STABLE = "keller"


def _uid(uri: str) -> str:
    return f"eta_{STABLE}_" + uri.strip("/").replace("/", "_")


def test_find_sources_by_address() -> None:
    """Inputs are found via the fixed addresses, writable twins included."""
    ids = [
        _uid("/264/10891/0/0/12013"),
        _uid("/264/10891/0/0/12120") + "_writable",
        _uid("/264/10891/0/0/12016"),
        _uid("/264/10201/0/0/12015"),
        _uid("/264/10891/0/0/12000"),
    ]
    found = find_sources(ids, STABLE)
    assert found == {
        "ash_used": ids[0],
        "ash_limit": ids[1],
        "consumption_total": ids[2],
        "stock": ids[3],
    }


def test_compute_fill_consumption_and_forecast() -> None:
    """Fill level, daily consumption and the days until full / empty."""
    values = {
        "ash_used": 150.0,
        "ash_limit": 1500.0,
        "consumption_total": 7770.0,
        "stock": 600.0,
    }
    out = compute(values, 7762.0, 7740.0, 20.0, date(2026, 11, 19))
    assert out["ash_fill"] == 10.0
    assert out["pellets_today"] == 8.0
    assert out["pellets_yesterday"] == 22.0
    assert out["pellets_avg"] == 20.0
    assert out["ash_days"] == 68  # 1350 kg left / 20 kg per day
    assert out["ash_date"] == date(2027, 1, 26)
    assert out["silo_days"] == 30
    assert out["silo_date"] == date(2026, 12, 19)


def test_compute_without_history() -> None:
    """No statistics yet: only the fill level, no forecast."""
    out = compute(
        {"ash_used": 100.0, "ash_limit": 1500.0}, None, None, None, date(2026, 11, 19)
    )
    assert out == {"ash_fill": 6.7}


def test_daily_consumption_counts_from_a_reset() -> None:
    """Per-day consumption; after a reset to zero the day counts what came since."""
    d = date(2026, 1, 1)
    rows = [(d, 100.0), (d + timedelta(days=1), 120.0), (d + timedelta(days=2), 5.0)]
    assert daily_consumption(rows) == {
        d + timedelta(days=1): 20.0,
        d + timedelta(days=2): 5.0,
    }


def _year(today: date, value, winter: float = 10.0) -> dict:
    """Daily values for the last 381 days; `value(k)` for days after last year's today."""
    base = today - timedelta(days=365)
    out = {}
    for k in range(-16, 365):
        out[base + timedelta(days=k)] = value(k) if k >= 0 else winter
    return out


def test_forecast_uses_last_year_curve() -> None:
    """Coming days use last year's consumption of the same days."""
    today = date(2026, 11, 19)
    daily = _year(today, lambda k: 50.0 if k < 30 else 10.0)
    for k in range(1, 15):  # last 14 days like last year: factor 1
        daily[today - timedelta(days=k)] = 10.0
    days, method = forecast_days(600.0, 10.0, daily, today)
    assert (days, method) == (12, "seasonal")  # 50 kg per day, not 60 days at 10


def test_forecast_scales_with_recent_consumption() -> None:
    """A colder start than last year shortens the forecast."""
    today = date(2026, 11, 19)
    daily = _year(today, lambda k: 10.0)
    for k in range(1, 15):
        daily[today - timedelta(days=k)] = 20.0  # twice last year's consumption
    days, _ = forecast_days(400.0, 20.0, daily, today)
    assert days == 20


def test_forecast_falls_back_to_average() -> None:
    """Less than a year of statistics: the 14-day average."""
    days, method = forecast_days(300.0, 15.0, {}, date(2026, 11, 19))
    assert (days, method) == (20.0, "average")


def test_terminal_language_from_menu_names() -> None:
    """Device name follows the language of the ETA menu names."""
    de = ["Kessel > Zählerstände > Gesamtverbrauch", "Puffer > Eingänge > Fühler 1"]
    en = ["Boiler > Counters > Total consumption", "Buffer > Inputs > Sensor 1"]
    assert terminal_language(de) == "de"
    assert terminal_language(en) == "en"
    assert terminal_language(["Caldaia > Contatori"]) == "en"


def test_find_sources_outside_temperature() -> None:
    """The outside temperature of the system block is an input."""
    ids = [_uid("/264/10891/0/0/12016"), _uid("/264/10241/0/0/12197")]
    assert find_sources(ids, STABLE) == {
        "consumption_total": ids[0],
        "outside": ids[1],
    }


def test_compute_with_signature() -> None:
    """The signature values are shown and the forecasts follow the temperature."""
    sig = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.874, sd=3.0, days=200)
    values = {"consumption_total": 7770.0, "stock": 170.0}
    out = compute(
        values, 7762.0, 7740.0, 50.0, date(2026, 11, 19), None, sig, [0.0] * 400
    )
    assert out["signature_balance"] == 15.0
    assert out["signature_slope"] == 1.0
    assert out["signature_base"] == 2.0
    assert out["signature_r2"] == 0.87
    assert out["silo_days"] == 10  # 17 kg per day at 0 °C, not 50 from the average
    assert out["method"] == "signature"


def test_compute_signature_without_temperatures_falls_back() -> None:
    """Without expected temperatures the previous methods forecast."""
    sig = Signature(base=2.0, slope=1.0, balance=15.0, r2=0.9, sd=3.0, days=200)
    out = compute(
        {"stock": 100.0}, None, None, 20.0, date(2026, 11, 19), None, sig, None
    )
    assert out["silo_days"] == 5
    assert out["method"] == "average"


def test_outside_candidates_in_role_order() -> None:
    """Both outside temperatures of the system block, sensor first."""
    ids = [
        _uid("/264/10241/0/0/12197"),
        _uid("/264/10891/0/0/12016"),
        _uid("/264/10241/0/11127/0"),
        _uid("/264/10241/0/11127/2054"),
    ]
    assert outside_candidates(ids, STABLE) == [ids[2], ids[0]]


def test_find_sources_heat_for_wood_chip_and_log_boilers() -> None:
    """The heat meter and the nominal power of the boiler are inputs."""
    ids = [_uid("/264/10561/14877/0/2273"), _uid("/264/10561/0/0/12026")]
    assert find_sources(ids, STABLE) == {"energy_total": ids[0], "power_max": ids[1]}


def test_compute_signature_in_kwh_does_not_forecast_the_store() -> None:
    """A heat signature (kWh) cannot say when the pellets in kg run out."""
    sig = Signature(base=10.0, slope=5.0, balance=15.0, r2=0.9, sd=3.0, days=200)
    out = compute(
        {"stock": 100.0},
        None,
        None,
        20.0,
        date(2026, 11, 19),
        None,
        sig,
        [0.0] * 400,
        False,
    )
    assert out["signature_slope"] == 5.0
    assert out["silo_days"] == 5
    assert out["method"] == "average"


def test_missing_sources_names_what_is_not_selected() -> None:
    """Consumption and outside temperature exist but are not selected."""
    total, outside = _uid("/264/10891/0/0/12016"), _uid("/264/10241/0/0/12197")
    conf = {
        "FLOAT_DICT": {
            total: {"friendly_name": "Kessel > Zählerstände > Gesamtverbrauch"},
            outside: {"friendly_name": "Sys > Außentemperatur"},
        },
        "chosen_float_sensors": [],
    }
    status = missing_sources(conf, STABLE)
    assert status["missing"] == [
        {
            "role": "consumption_total",
            "name": "Kessel > Zählerstände > Gesamtverbrauch",
        },
        {"role": "outside", "name": "Sys > Außentemperatur"},
    ]
    assert not status["no_source"]
    conf["chosen_float_sensors"] = [total, outside]
    assert missing_sources(conf, STABLE)["missing"] == []


def test_missing_sources_without_any_counter() -> None:
    """A plant without consumption or heat counter: no analytics possible."""
    conf = {
        "FLOAT_DICT": {_uid("/264/10241/0/0/12197"): {}},
        "chosen_float_sensors": [],
    }
    assert missing_sources(conf, STABLE)["no_source"]


def test_wood_chip_boiler_uses_the_ash_box_counter() -> None:
    """Without the pellet total counter the fuel since the ash box counts (kg)."""
    from custom_components.eta_webservices.analytics.entity import _specs_for

    ids = [_uid("/264/10561/0/0/12013"), _uid("/264/10241/0/0/12197")]
    sources = find_sources(ids, STABLE)
    assert sources == {"ash_used": ids[0], "outside": ids[1]}
    keys = {spec.key for spec in _specs_for(sources)}
    assert {
        "signature_balance",
        "signature_deviation",
        "cost_month",
        "used_month",
    } <= keys
    assert (
        not {"pellets_today", "silo_date"} & keys
    )  # pellet names, store forecast need more


def test_log_wood_boiler_uses_full_load_hours() -> None:
    """Without a fuel counter or heat meter the full-load hours are the source."""
    from custom_components.eta_webservices.analytics.entity import _specs_for

    ids = [
        _uid("/264/10391/0/0/12153"),
        _uid("/264/10391/12488/0/1053"),
        _uid("/264/10241/0/0/12197"),
    ]
    sources = find_sources(ids, STABLE)
    assert sources == {"fullload": ids[0], "power_max": ids[1], "outside": ids[2]}
    keys = {spec.key for spec in _specs_for(sources)}
    assert {"signature_balance", "signature_slope", "signature_r2"} <= keys
    assert not {"cost_month", "pellets_today"} & keys  # no fuel counter in kg


def test_log_wood_gets_wood_and_cost_sensors() -> None:
    """A pure log wood boiler: wood in rm, costs per rm; a Twin is no log wood."""
    from custom_components.eta_webservices.analytics.entity import _specs_for
    from custom_components.eta_webservices.analytics.sources import is_log_wood

    ids = [
        _uid("/264/10391/0/0/12153"),
        _uid("/264/10391/12488/0/1053"),
        _uid("/264/10241/0/0/12197"),
    ]
    assert is_log_wood(ids, STABLE)
    keys = {spec.key for spec in _specs_for(find_sources(ids, STABLE), wood=True)}
    assert {"wood_season", "used_month", "cost_month", "price_avg"} <= keys
    twin = [*ids, _uid("/264/10401/0/0/12016")]
    assert not is_log_wood(twin, STABLE)


def test_wood_chip_ash_box_forecast_without_pellet_counter() -> None:
    """The ash box forecast works with the ash box counter alone."""
    from custom_components.eta_webservices.analytics.entity import _specs_for

    ids = [_uid("/264/10561/0/0/12013"), _uid("/264/10561/0/0/12120")]
    keys = {spec.key for spec in _specs_for(find_sources(ids, STABLE))}
    assert {"ash_fill", "ash_days", "ash_date"} <= keys


def test_ignitions_counter_gives_ignition_sensors() -> None:
    """The ignition counter adds its sensors; per ignition also needs full-load hours."""
    from custom_components.eta_webservices.analytics.entity import _specs_for

    ign = _uid("/264/10891/0/0/12018")
    fullload = _uid("/264/10891/0/0/12153")
    sources = find_sources([ign, fullload], STABLE)
    assert sources == {"ignitions": ign, "fullload": fullload}
    keys = {spec.key for spec in _specs_for(sources)}
    assert {
        "ignitions_today",
        "ignitions_yesterday",
        "ignitions_avg",
        "fullload_per_ignition",
    } <= keys
    only = {spec.key for spec in _specs_for(find_sources([ign], STABLE))}
    assert "ignitions_avg" in only
    assert "fullload_per_ignition" not in only


async def test_ignition_values_today_average_and_per_ignition(hass) -> None:
    """Ignitions today from the counter, per day, full-load hours per ignition."""
    from custom_components.eta_webservices.analytics.coordinator import (
        EtaAnalyticsCoordinator,
    )

    today = date(2026, 12, 13)
    days = [today - timedelta(days=k) for k in range(16, 0, -1)]

    class FakeHistory:
        def unit(self, unique_id):
            return "h"

        async def daily(self, unique_id, count, kind):
            # counter at the end of each day: 5 ignitions / 10 full-load hours a day
            step = 5 if unique_id == "ign" else 10
            return {d: 100.0 + step * i for i, d in enumerate(days)}

        async def midnight_values(self, unique_id, avg_days):
            return 175.0, 170.0, None

    coordinator = EtaAnalyticsCoordinator(
        hass, {}, {"ignitions": "ign", "fullload": "fl"}
    )
    coordinator.history = FakeHistory()
    out = await coordinator._ignition_values(today, {"ignitions": 178.0})
    assert out["ignitions_today"] == 3.0
    assert out["ignitions_yesterday"] == 5.0
    assert out["ignitions_avg"] == 5.0
    assert out["fullload_per_ignition"] == 2.0

    # the full-load hours are recorded since three days only
    class LateHours(FakeHistory):
        async def daily(self, unique_id, count, kind):
            counter = await super().daily(unique_id, count, kind)
            return counter if unique_id == "ign" else dict(list(counter.items())[-4:])

    coordinator = EtaAnalyticsCoordinator(
        hass, {}, {"ignitions": "ign", "fullload": "fl"}
    )
    coordinator.history = LateHours()
    out = await coordinator._ignition_values(today, {"ignitions": 178.0})
    assert out["fullload_per_ignition"] == 2.0


@pytest.mark.parametrize(("days", "since"), [(20, "2026-11-23"), (400, None)])
async def test_boiler_hours_name_their_period(hass, days: int, since) -> None:
    """Recorded for less than a year: no claim about twelve months."""
    from custom_components.eta_webservices.analytics.coordinator import (
        EtaAnalyticsCoordinator,
    )

    today = date(2026, 12, 13)
    start = datetime(2026, 12, 13) - timedelta(days=days)

    class FakeHistory:
        def unit(self, unique_id):
            return "h" if unique_id else None

        def value(self, unique_id):
            return None

        async def hourly(self, unique_id, count, kind="max"):
            if unique_id != "fl":
                return []
            return [(start + timedelta(hours=k), 100.0) for k in range(24 * days)]

        async def daily(self, unique_id, count, kind):
            return {}

    coordinator = EtaAnalyticsCoordinator(hass, {}, {"fullload": "fl"})
    coordinator.history = FakeHistory()
    await coordinator._boiler_values(today, {"fullload": 100.0})
    assert coordinator.boiler_view["hours_since"] == since
    assert coordinator.boiler_view["year_hours"] == 0


async def test_heat_series_without_outside_temperature(hass) -> None:
    """Without an outside temperature the heat per day still fills the series."""
    from custom_components.eta_webservices.analytics.coordinator import (
        EtaAnalyticsCoordinator,
    )

    today = date(2026, 12, 13)
    days = [today - timedelta(days=k) for k in range(5, 0, -1)]

    class FakeHistory:
        async def daily(self, unique_id, count, kind):
            return {d: 1000.0 + 50 * i for i, d in enumerate(days)}

    coordinator = EtaAnalyticsCoordinator(hass, {}, {"energy_total": "heat"})
    coordinator.history = FakeHistory()
    await coordinator._signature_values(today, {})
    assert coordinator._series == dict.fromkeys(days[1:], 50.0)
    assert coordinator._signature is None


def test_month_sum_resets_and_pellet_energy() -> None:
    """Sums that start again are totals with a reset; pellets give fuel energy."""
    from custom_components.eta_webservices.analytics.entity import SPECS, _specs_for

    by_key = {spec.key: spec for spec in SPECS}
    assert by_key["used_month"].resets == "month"
    assert by_key["ignitions_today"].resets == "day"
    keys = {
        s.key for s in _specs_for(find_sources([_uid("/264/10891/0/0/12016")], STABLE))
    }
    assert "pellet_energy" in keys


async def test_boiler_hours_estimated_from_the_pellets(hass) -> None:
    """Full-load hours enabled late: the months before come from the pellets."""
    from custom_components.eta_webservices.analytics.coordinator import (
        EtaAnalyticsCoordinator,
    )

    today = date(2026, 12, 13)
    start = datetime(2026, 12, 13) - timedelta(days=20)

    class FakeHistory:
        def unit(self, unique_id):
            return {"fl": "h", "kg": "kg"}.get(unique_id)

        def value(self, unique_id):
            return None

        async def hourly(self, unique_id, count, kind="max"):
            hours = [start + timedelta(hours=k) for k in range(480)]
            if unique_id == "kg":  # 1 kg an hour, 5 kg per full-load hour
                return [(at, 1000.0 + k) for k, at in enumerate(hours)]
            return [(at, 300.0) for at in hours[-24:]] if unique_id == "fl" else []

        async def daily(self, unique_id, count, kind):
            return {}

    coordinator = EtaAnalyticsCoordinator(
        hass, {}, {"fullload": "fl", "consumption_total": "kg"}
    )
    coordinator.history = FakeHistory()
    values = {"fullload": 300.0, "consumption_total": 1500.0}
    out = await coordinator._boiler_values(today, values)
    view = coordinator.boiler_view
    assert view["load"] == pytest.approx(19, abs=0.5)
    assert (view["load_estimated"], view["year_estimated"]) == (True, True)
    assert view["year_hours"] == pytest.approx(91, abs=1)
    assert view["months"][0]["estimated"] is True
    # the sensor shows only what was measured
    assert out["boiler_load"] == 0


@pytest.mark.parametrize(
    ("block", "metered", "wood", "heat"),
    [
        ("10561", False, False, 1200),
        ("10391", False, True, 1200),
        ("10921", True, True, 950),
    ],
)
async def test_heat_of_boilers_without_pellets(
    hass, block: str, metered: bool, wood: bool, heat: float
) -> None:
    """Wood chips and log wood: heat meter, else full-load hours x power."""
    from custom_components.eta_webservices.analytics.coordinator import (
        EtaAnalyticsCoordinator,
    )

    today = date(2026, 12, 13)
    start = datetime(2026, 12, 3)
    hours, meter = f"eta_k_24_{block}_0_0_12153", "meter"

    class FakeHistory:
        def unit(self, unique_id):
            return {hours: "h", meter: "kWh"}.get(unique_id)

        def value(self, unique_id):
            return 30.0 if unique_id == "power" else None

        async def hourly(self, unique_id, count, kind="max"):
            if unique_id != hours:  # 4 full-load hours a day
                return []
            return [
                (start + timedelta(hours=k), k // 24 * 4 + min(k % 24, 4))
                for k in range(241)
            ]

        async def daily(self, unique_id, count, kind):
            if unique_id != meter:
                return {}
            return {start.date() + timedelta(days=k): 95.0 * k for k in range(11)}

    sources = {"fullload": hours, "power_max": "power"}
    if metered:
        sources["energy_total"] = meter
    coordinator = EtaAnalyticsCoordinator(hass, {}, sources)
    coordinator.history = FakeHistory()
    await coordinator._boiler_values(today, {"power_max": 30.0})
    view = coordinator.boiler_view
    assert view["wood"] is wood
    assert view["heat_calculated"] is not metered
    assert view["year_heat"] == pytest.approx(heat, abs=1)
    assert view["year_share"] is None


async def test_daily_leaves_out_the_running_day(hass) -> None:
    """The recorder also returns today's row, which would count today twice."""
    midnight = dt_util.start_of_local_day()

    class Recorded(History):
        def entity_id(self, unique_id):
            return "sensor.consumption"

        async def stats(self, entity_id, start, end, period="hour", kind="max"):
            return [
                {"start": (midnight - timedelta(days=k)).timestamp(), kind: 100.0 - k}
                for k in (2, 1, 0)
            ]

    today = midnight.date()
    assert await Recorded(hass).daily("consumption", 2, "max") == {
        today - timedelta(days=2): 98.0,
        today - timedelta(days=1): 99.0,
    }
