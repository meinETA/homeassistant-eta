"""Twin boilers: pellets and log wood in one energy signature."""

from datetime import date, timedelta
import math
import random
from unittest.mock import patch

import pytest

from custom_components.eta_webservices.analytics import (
    coordinator as coordinator_module,
    find_sources,
    missing_sources,
    twin,
)
from custom_components.eta_webservices.analytics.coordinator import (
    EtaAnalyticsCoordinator,
)
from custom_components.eta_webservices.analytics.sources import is_log_wood
from custom_components.eta_webservices.const import CHOSEN_FLOAT_SENSORS, FLOAT_DICT
from homeassistant.util import dt as dt_util

STABLE = "keller"
TODAY = date(2026, 12, 24)
# the simulated house: kg pellets per day = 4 + 1.8 per degree below 16 °C, and
# one full-load hour of the wood part gives the heat of 5.9 kg
BASE, SLOPE, BALANCE, FACTOR = 4.0, 1.8, 16.0, 5.9


def _uid(uri: str) -> str:
    return f"eta_{STABLE}_" + uri.strip("/").replace("/", "_")


KG, STOCK, OUTSIDE = (
    _uid("/40/10401/0/0/12016"),
    _uid("/40/10201/0/0/12015"),
    _uid("/120/10241/0/0/12197"),
)
PELLET_HOURS, PELLET_POWER = _uid("/40/10401/0/0/12153"), _uid("/40/10401/12488/0/1053")
WOOD_HOURS, WOOD_POWER = _uid("/48/10391/0/0/12153"), _uid("/48/10391/12488/0/1053")
METER, WOOD_FLUE = _uid("/48/10391/14877/0/2273"), _uid("/48/10391/0/0/12162")
PELLET_IGNITIONS = _uid("/40/10401/0/0/12018")


def _house(days: int = 730, wood_share: float = 0.5, seed: int = 1):
    """Pellets (kg), wood (full-load hours) and temperature per day.

    Wood is burnt in some weeks, in bursts that fill the buffer for days.
    """
    rnd = random.Random(seed)
    kg, hours, temps = {}, {}, {}
    drift, capacity = 0.0, 50.0
    level = capacity / 2
    for k in range(days, 0, -1):
        day = TODAY - timedelta(days=k)
        drift = 0.75 * drift + rnd.gauss(0, 2.4)
        season = math.cos(2 * math.pi * (day.timetuple().tm_yday - 20) / 365)
        temps[day] = 9 - 10 * season + drift
        need = BASE + SLOPE * max(0.0, BALANCE - temps[day])
        level -= need * rnd.gauss(1, 0.08)
        pellets = wood = 0.0
        if random.Random(seed * 999 + k // 7).random() < wood_share:
            while level < capacity * 0.25:
                wood += 30.0
                level += 30.0
        if level < capacity * 0.25:
            pellets = capacity * 0.25 - level
            level += pellets
        kg[day], hours[day] = pellets, wood / FACTOR
    return kg, hours, temps


def test_parts_of_a_twin_are_not_mixed() -> None:
    """The boiler roles are those of the pellet part, the wood part has its own."""
    ids = [
        WOOD_HOURS, WOOD_POWER, WOOD_FLUE, METER,
        KG, PELLET_HOURS, PELLET_IGNITIONS, OUTSIDE,
    ]  # fmt: skip
    assert find_sources(ids, STABLE) == {
        "consumption_total": KG,
        "fullload": PELLET_HOURS,
        "ignitions": PELLET_IGNITIONS,
        "wood_fullload": WOOD_HOURS,
        "wood_power_max": WOOD_POWER,
        "energy_total": METER,
        "wood_flue_gas": WOOD_FLUE,
        "outside": OUTSIDE,
    }
    # the pellet part of a Twin is no log wood boiler, whatever is selected
    assert not is_log_wood([WOOD_HOURS, PELLET_HOURS], STABLE)
    assert is_log_wood([WOOD_HOURS], STABLE)
    assert find_sources([WOOD_HOURS, WOOD_FLUE], STABLE) == {
        "fullload": WOOD_HOURS,
        "flue_gas": WOOD_FLUE,
    }


def test_missing_hours_of_the_wood_part_are_named() -> None:
    """Without them the shared signature is not possible."""
    conf = {
        FLOAT_DICT: {
            uid: {"friendly_name": f"Name {uid}"} for uid in (KG, WOOD_HOURS, OUTSIDE)
        },
        CHOSEN_FLOAT_SENSORS: [KG, OUTSIDE, _uid("/48/10391/0/0/12000")],
    }
    assert missing_sources(conf, STABLE)["missing"] == [
        {"role": "wood_fullload", "name": f"Name {WOOD_HOURS}"}
    ]
    conf[CHOSEN_FLOAT_SENSORS].append(WOOD_HOURS)
    assert missing_sources(conf, STABLE)["missing"] == []


@pytest.mark.parametrize("wood_share", [0.1, 0.3, 0.6, 0.8])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_factor_is_learned_from_the_house(wood_share: float, seed: int) -> None:
    """Neither heat meter nor nominal power: found within 15 %."""
    kg, hours, temps = _house(365, wood_share, seed)
    found = twin.wood_factor(kg, hours, temps, {}, None)
    assert found is not None
    assert found.source == twin.LEARNED
    assert found.kg_per_hour == pytest.approx(FACTOR, rel=0.15)


def test_heat_meter_wins_when_it_makes_sense() -> None:
    """A meter that counts both parts gives the factor exactly."""
    kg, hours, temps = _house(365)
    heat = {d: 3.9 * (kg[d] + FACTOR * hours[d]) for d in kg}
    found = twin.wood_factor(kg, hours, temps, heat, 30.0)
    assert found == twin.WoodFactor(
        pytest.approx(FACTOR), twin.METER, pytest.approx(3.9)
    )
    # a meter that hardly counts the pellets does not measure this boiler
    other = {d: 0.5 * kg[d] + 20 * hours[d] for d in kg}
    found = twin.wood_factor(kg, hours, temps, other, 30.0)
    assert found.source == twin.LEARNED


@pytest.mark.parametrize("per_kg", [2.9, 3.9, 4.8])
def test_heat_meter_fills_days_without_hours(per_kg: float) -> None:
    """The entity of the hours was disabled for months: the meter knows the wood."""
    kg, hours, temps = _house(365)
    heat = {d: per_kg * (kg[d] + FACTOR * hours[d]) for d in kg}
    gap = sorted(hours)[60:240]
    known = {d: h for d, h in hours.items() if d not in gap}
    found = twin.wood_factor(kg, known, temps, heat, 30.0)
    assert found.source == twin.METER
    wood = twin.wood_as_pellets(kg, known, heat, found)
    assert wood == pytest.approx({d: h * FACTOR for d, h in hours.items()}, abs=0.01)
    # without the meter these days stay unknown
    learned = twin.WoodFactor(FACTOR, twin.LEARNED)
    assert twin.wood_as_pellets(kg, known, heat, learned).keys() == known.keys()


def test_only_wood_uses_meter_or_nominal_power() -> None:
    """Nothing to compare with: the meter, else the nominal power, else nothing."""
    kg, hours, temps = _house(365, 1.1)
    kg = dict.fromkeys(kg, 0.0)
    heat = {d: 23.6 * h for d, h in hours.items()}
    assert twin.wood_factor(kg, hours, temps, heat, 30.0) == twin.WoodFactor(
        pytest.approx(5.9), twin.METER, twin.PELLET_HEAT_KWH_PER_KG
    )
    assert twin.wood_factor(kg, hours, temps, {}, 30.0) == twin.WoodFactor(
        6.0, twin.NOMINAL
    )
    assert twin.wood_factor(kg, hours, temps, {}, None) is None


def test_pellet_shares_follow_last_year() -> None:
    """Now as in the last 30 days, later as in the same month last year."""
    days = [TODAY - timedelta(days=k) for k in range(365, 0, -1)]
    kg = {d: 10.0 if d.month == 3 or (TODAY - d).days <= 30 else 0.0 for d in days}
    wood = {d: 10.0 - kg[d] if d.month in (3, 4, 12) else 0.0 for d in days}
    shares = twin.pellet_shares(kg, wood, TODAY, 365)
    assert shares[0] == 1.0
    assert shares[(date(2027, 3, 10) - TODAY).days] == 1.0
    assert shares[(date(2027, 4, 10) - TODAY).days] == 0.0


class FakeHistory:
    """Counters and temperatures of the simulated house."""

    def __init__(self, house, wood_from: int = 0, power=30.0, enabled=True) -> None:
        """Hours of the wood part are recorded from the day `wood_from`."""
        kg, hours, self.temps = house
        self.power, self.is_enabled = power, enabled
        self.counters = {
            KG: self._count(kg),
            WOOD_HOURS: self._count(
                {d: h * 3600 for d, h in list(hours.items())[wood_from:]}
            ),
        }

    @staticmethod
    def _count(per_day):
        total, out = 5000.0, {}
        for day, used in per_day.items():
            total += used
            out[day] = total
        return out

    def enabled(self, unique_id):
        """Whether the hours of the wood part are recorded."""
        return self.is_enabled

    def value(self, unique_id):
        """Current state."""
        if unique_id == WOOD_POWER:
            return self.power
        if unique_id == STOCK:
            return 3000.0
        counter = self.counters.get(unique_id)
        return list(counter.values())[-1] if counter else None

    def unit(self, unique_id):
        """Unit of the state."""
        return {WOOD_HOURS: "s"}.get(unique_id)

    async def daily(self, unique_id, days, kind):
        """Value per day."""
        return self.temps if unique_id == OUTSIDE else self.counters.get(unique_id, {})

    async def hourly(self, unique_id, days, kind="max"):
        """No hourly values."""
        return []

    async def midnight_values(self, unique_id, avg_days):
        """Last midnight, the one before and the average."""
        values = list(self.counters.get(unique_id, {}).values())
        return (values[-1], values[-2], 10.0) if values else (None, None, None)


SOURCES = {
    "consumption_total": KG,
    "wood_fullload": WOOD_HOURS,
    "wood_power_max": WOOD_POWER,
    "stock": STOCK,
    "outside": OUTSIDE,
}


async def _run(hass, history, sources=None):
    coordinator = EtaAnalyticsCoordinator(hass, {}, sources or SOURCES)
    coordinator.history = history
    now = dt_util.as_local(dt_util.utc_from_timestamp(0)).replace(
        year=TODAY.year, month=TODAY.month, day=TODAY.day, hour=12
    )
    with patch.object(coordinator_module.dt_util, "now", return_value=now):
        data = await coordinator._async_update_data()
        return coordinator, data, coordinator.view


async def test_signature_of_a_twin(hass) -> None:
    """The curve is that of the house, not of the pellets alone."""
    house = _house()
    coordinator, data, _ = await _run(hass, FakeHistory(house))

    signature = coordinator._signature
    assert signature.slope == pytest.approx(SLOPE, rel=0.12)
    assert signature.balance == pytest.approx(BALANCE, abs=1.5)
    assert signature.r2 > 0.9
    view = coordinator.signature_view
    assert view["unit"] == "kg"
    assert view["twin"]["source"] == "learned"
    assert view["twin"]["factor"] == pytest.approx(FACTOR, rel=0.15)
    # wood saves pellets: the store lasts longer than with pellets alone
    assert view["forecast"]["only_pellets"] < view["forecast"]["date"]
    assert data["silo_date"].isoformat() == view["forecast"]["date"]

    kg, hours, _temps = house
    factor = coordinator.wood_factor.kg_per_hour
    day = TODAY - timedelta(days=1)
    row = coordinator.day_rows[-1]
    assert row[0] == day.isoformat()
    assert row[1] == pytest.approx(kg[day] + hours[day] * factor, abs=0.1)
    assert row[5] == pytest.approx(hours[day] * factor, abs=0.1)
    month = next(m for m in coordinator.month_rows if m["month"] == "2026-11")
    assert 0 < month["wood"] < month["used"]
    # pellets alone: what was burnt this month, without the wood
    december = sum(v for d, v in kg.items() if (d.year, d.month) == (2026, 12))
    assert data["used_month"] == pytest.approx(december, abs=0.2)


async def test_wood_hours_recorded_later(hass) -> None:
    """The pellets of the time before stay visible, without a comparison."""
    coordinator, _, _ = await _run(hass, FakeHistory(_house(), wood_from=600))
    assert coordinator._signature.days < 131
    first, last = coordinator.day_rows[0], coordinator.day_rows[-1]
    assert first[2] is None
    assert first[5] is None
    assert last[2] is not None
    assert coordinator.month_rows[-3]["expected"] is not None
    assert coordinator.month_rows[0]["expected"] is None


async def test_heat_meter_gives_the_whole_year(hass) -> None:
    """Hours recorded for four months only: with the meter the curve has all days."""
    kg, hours, temps = _house()
    history = FakeHistory((kg, hours, temps), wood_from=600)
    history.counters[METER] = history._count(
        {d: 3.0 * (kg[d] + FACTOR * hours[d]) for d in kg}
    )
    coordinator, _, _ = await _run(hass, history, SOURCES | {"energy_total": METER})
    assert coordinator.signature_view["twin"]["source"] == "meter"
    assert coordinator._signature.days > 350
    assert coordinator._signature.slope == pytest.approx(SLOPE, rel=0.1)
    assert coordinator._signature.base == pytest.approx(BASE, rel=0.3)
    assert coordinator.month_rows[-12]["expected"] is not None


async def test_store_of_a_twin_lasts_for_years(hass) -> None:
    """Mostly wood: no jump to the mean of the last days after three years."""
    coordinator, data, _ = await _run(hass, FakeHistory(_house(wood_share=0.9)))
    forecast = coordinator.signature_view["forecast"]
    assert 3 * 365 < forecast["days"] < 10 * 365
    assert forecast["only_pellets"] < forecast["early"] < forecast["date"]
    assert data["method"] == "signature"
    assert data["silo_date"].isoformat() == forecast["date"]


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
async def test_first_winter_does_not_expect_too_much(hass, seed: int) -> None:
    """Recorded since autumn, no warm days yet: the past use is met."""
    house = _house(seed=seed)
    coordinator, _, _ = await _run(hass, FakeHistory(house, wood_from=660))
    rows = [r for r in coordinator.day_rows if r[2] is not None]
    assert sum(r[2] for r in rows) == pytest.approx(sum(r[1] for r in rows), rel=0.15)


async def test_no_curve_from_the_pellets_alone(hass) -> None:
    """Wood was burnt, but nothing tells how much heat it gave: no wrong curve."""
    coordinator, _, _ = await _run(
        hass, FakeHistory(_house(), wood_from=700, power=None)
    )
    assert coordinator.wood_factor is None
    assert coordinator.signature_view is None


async def test_wood_hours_not_loaded_yet(hass) -> None:
    """Right after startup: no curve of the pellets alone, the next run learns."""
    history = FakeHistory(_house())
    with patch.object(history, "value", return_value=None):
        coordinator, _, _ = await _run(hass, history)
    assert coordinator.signature_view is None
    assert coordinator._signature_day is None


async def test_disabled_wood_hours_do_not_block_the_pellets(hass) -> None:
    """The signature of the pellets works like without the wood part."""
    history = FakeHistory(_house(wood_share=0.0), enabled=False)
    coordinator, _, _ = await _run(hass, history)
    assert coordinator.signature_view["twin"] is None
    assert coordinator._signature.slope == pytest.approx(SLOPE, rel=0.1)


async def test_boiler_view_of_both_parts(hass) -> None:
    """Pellets and log wood show their own counters, with the shared flue gas."""
    wood_starts, pellet_flue = _uid("/48/10391/0/0/12018"), _uid("/40/10401/0/0/12162")
    start = dt_util.start_of_local_day(TODAY - timedelta(days=10))

    class Hourly(FakeHistory):
        def unit(self, unique_id):
            return "s" if unique_id in (PELLET_HOURS, WOOD_HOURS) else None

        async def hourly(self, unique_id, days, kind="max"):
            # the wood part burns 6 h a day at full load, the pellets one hour
            burn = {WOOD_HOURS: 6, PELLET_HOURS: 1}.get(unique_id)
            if unique_id == pellet_flue:
                return [
                    (start + timedelta(hours=k), 180.0 if 1 <= k % 24 <= 6 else 50.0)
                    for k in range(240)
                ]
            total, out = 0.0, []
            for k in range(240 if burn else 0):
                total += 3600 if 1 <= k % 24 <= burn else 0
                out.append((start + timedelta(hours=k), total))
            return out

    history = Hourly(_house())
    days = [TODAY - timedelta(days=k) for k in range(15, 0, -1)]
    history.counters[wood_starts] = {d: 100.0 + 2 * i for i, d in enumerate(days)}
    history.counters[WOOD_HOURS] = {d: 21600.0 * i for i, d in enumerate(days)}
    sources = SOURCES | {
        "fullload": PELLET_HOURS,
        "flue_gas": pellet_flue,
        "wood_ignitions": wood_starts,
    }
    coordinator, data, _ = await _run(hass, history, sources)
    pellets, wood = coordinator.boiler_view, coordinator.wood_view
    assert pellets["load"] == pytest.approx(100 / 24, abs=0.1)
    assert wood["load"] == pytest.approx(600 / 24, abs=0.2)
    assert wood["flue"] == 180.0
    assert (wood["ignitions"], wood["per_ignition"]) == (2.0, 3.0)
    assert wood["fullload_total"] == 84.0
    # the sensors stay those of the pellet part
    assert data["boiler_load"] == pellets["load"]
    assert coordinator.view()["boiler_wood"] is wood


async def test_no_second_boiler_without_a_twin(hass) -> None:
    """Other boilers get no switch."""
    sources = {"consumption_total": KG, "outside": OUTSIDE}
    _coordinator, _, view = await _run(hass, FakeHistory(_house()), sources)
    assert view()["boiler_wood"] is None


ESH_HOURS, ESH_METER = _uid("/272/10921/0/0/12153"), _uid("/272/10921/14877/0/2273")
ESH_POWER = _uid("/272/10921/0/0/14943")
BURNER_KG, BURNER_HOURS = _uid("/264/10891/0/0/12016"), _uid("/264/10891/0/0/12153")
BURNER_POWER = _uid("/264/10891/0/0/14943")


@pytest.mark.parametrize("turned", [False, True])
def test_esh_with_and_without_its_pellet_unit(turned: bool) -> None:
    """The eSH is a log wood boiler, with the pellet unit a Twin."""
    ids = [ESH_HOURS, ESH_METER, ESH_POWER]
    assert is_log_wood(ids, STABLE)
    assert find_sources(ids, STABLE) == {
        "fullload": ESH_HOURS,
        "energy_total": ESH_METER,
        "el_energy": ESH_POWER,
    }
    ids += [BURNER_KG, BURNER_HOURS, BURNER_POWER]
    ids = ids[::-1] if turned else ids
    assert not is_log_wood(ids, STABLE)
    assert find_sources(ids, STABLE) == {
        "consumption_total": BURNER_KG,
        "fullload": BURNER_HOURS,
        "el_energy": BURNER_POWER,
        "wood_fullload": ESH_HOURS,
        "wood_el_energy": ESH_POWER,
        "energy_total": ESH_METER,
    }
    # the same pellet unit alone is a pellet boiler
    assert "wood_fullload" not in find_sources([BURNER_KG, BURNER_HOURS], STABLE)


async def test_esh_twin_uses_the_heat_meter(hass) -> None:
    """Its full-load hours do not follow the heat, the signature still fits."""
    kg, hours, temps = _house()
    rnd = random.Random(3)
    history = FakeHistory(
        (kg, {d: h * rnd.uniform(0.2, 1) for d, h in hours.items()}, temps)
    )
    history.counters[ESH_HOURS] = history.counters.pop(WOOD_HOURS)
    history.counters[ESH_METER] = history._count(
        {d: 4.0 * (kg[d] + FACTOR * hours[d]) for d in kg}
    )
    sources = SOURCES | {"wood_fullload": ESH_HOURS, "energy_total": ESH_METER}
    del sources["wood_power_max"]
    coordinator, _, _ = await _run(hass, history, sources)
    assert coordinator.wood_factor.source == "meter"
    assert coordinator._signature.slope == pytest.approx(SLOPE, rel=0.12)
    assert coordinator._signature.r2 > 0.9


async def test_heat_of_a_twin_is_split(hass) -> None:
    """Each part shows its own heat, together it is that of the meter."""

    class Metered(FakeHistory):
        def unit(self, unique_id):
            return {METER: "kWh", WOOD_HOURS: "s", PELLET_HOURS: "s"}.get(unique_id)

    kg, hours, temps = _house()
    history = Metered((kg, hours, temps))
    heat = {d: 3.0 * (kg[d] + FACTOR * hours[d]) for d in kg}
    history.counters[METER] = history._count(heat)
    sources = SOURCES | {"energy_total": METER, "fullload": PELLET_HOURS}
    coordinator, _, view = await _run(hass, history, sources)
    pellets, wood = coordinator.boiler_view, coordinator.wood_view
    assert (pellets["wood"], wood["wood"]) == (False, True)
    year = sum(v for d, v in heat.items() if (TODAY - d).days <= 365)
    assert pellets["year_heat"] + wood["year_heat"] == pytest.approx(year, abs=2)
    assert pellets["year_share"] + wood["year_share"] == pytest.approx(100, abs=1)
    assert wood["saved_kg"] == pytest.approx(
        sum(h * FACTOR for d, h in hours.items() if (TODAY - d).days <= 365), rel=0.05
    )
    assert "pellet_price" in view()
