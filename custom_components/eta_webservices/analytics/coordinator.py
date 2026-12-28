"""Recomputes the analytics of one plant every few minutes.

Expensive work runs at most once a day (statistics of two years, the energy
signature, the search for deliveries); every run only adds the current values.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import boiler, twin, views
from .const import (
    AVG_DAYS,
    BOILER_DAYS,
    CONSUMPTION_ROLES,
    DEVICE_NAMES,
    HISTORY_DAYS,
    HORIZON_DAYS,
    KG_ROLES,
    PELLET_KWH_PER_KG,
    SIGNATURE_DAYS,
    TWIN_HORIZON_DAYS,
    UPDATE_MINUTES,
    WOOD_DEFAULT,
    WOOD_EFFICIENCY,
    WOOD_KWH_PER_RM,
    WOOD_TYPE_DATA,
)
from .deliveries import Costs, detect_jumps, fifo_costs, new_deliveries
from .delivery_store import DeliveryStore
from .forecast import compute, daily_consumption
from .history import History
from .signature import Signature, expected_temperatures, fit
from .sources import is_esh, is_wood_value

_LOGGER = logging.getLogger(__name__)
# first search for deliveries: the whole history; afterwards only the last days
SCAN_ALL_DAYS = 3650
SCAN_RECENT_DAYS = 3
# a day below this outside temperature counts as a heating day (for "collecting")
HEATING_BELOW = 15.0


class EtaAnalyticsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Computed values of one plant; also holds what the card's tab shows."""

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict,
        sources: dict[str, str],
        outside: list[str] | None = None,
        entry_id: str = "",
        wood: bool = False,
    ) -> None:
        """Set up for one plant; sources maps role -> unique_id."""
        super().__init__(
            hass,
            _LOGGER,
            name="ETA analytics",
            update_interval=timedelta(minutes=UPDATE_MINUTES),
        )
        self.sources = sources
        self.config = config
        self.history = History(hass)
        self.device_name = DEVICE_NAMES["en"]
        self.currency = hass.config.currency
        # the fuel counter in kg: pellets in total, else since the ash box was emptied
        self.kg_role = next((r for r in KG_ROLES if r in sources), None)
        # what the signature learns from (best first, see CONSUMPTION_ROLES)
        self.signature_source = next(
            (r for r in CONSUMPTION_ROLES if r in sources), None
        )
        # full-load hours are turned into heat with the nominal power (estimated)
        self.signature_unit = {
            "consumption_total": "kg",
            "ash_used": "kg",
            "energy_total": "kWh",
            "fullload": "kWh" if "power_max" in sources else "h",
        }.get(self.signature_source or "", "kWh")
        # log wood boiler without fuel counter: wood in stacked cubic metres (rm),
        # from the heat and the wood type; deliveries and costs then count rm
        self.entry_id = entry_id
        self.wood = wood and self.kg_role is None and self.signature_unit == "kWh"
        self.fuel_unit = "kg" if self.kg_role else "rm" if self.wood else None
        # outside temperatures to choose from (most history wins)
        self.outside = outside or ([sources["outside"]] if "outside" in sources else [])
        # pellet deliveries (detected from the store level, prices entered by the user)
        self.deliveries = DeliveryStore(hass, entry_id) if entry_id else None
        self.missing: dict[str, Any] = {"missing": [], "no_source": False}
        # refreshed hourly / daily
        self._midnight: tuple[
            datetime, tuple[float | None, float | None, float | None]
        ] = (
            datetime.min.replace(tzinfo=dt_util.UTC),
            (None, None, None),
        )
        self._daily_day: date | None = None
        self._daily: dict[date, float] = {}
        self._signature_day: date | None = None
        self._signature: Signature | None = None
        self._temps_ahead: list[float | None] | None = None
        self._temps: dict[date, float] = {}
        self._points: list[list[Any]] = []
        self._series: dict[date, float] = {}
        self._collect: dict[str, Any] = {}
        self._scanned: date | None = None
        self._start_stock = 0.0
        # Twin: log wood per day as kg of pellets, and how it was converted
        self.twin = "consumption_total" in sources and "wood_fullload" in sources
        self.wood_factor: twin.WoodFactor | None = None
        self._wood_kg: dict[date, float] = {}
        self._shares: list[float] | None = None
        # wood was burnt, but nothing tells yet how much heat that is
        self._wood_unknown = False
        # results of the last run (sensors and card)
        self.costs: Costs | None = None
        self.signature_view: dict[str, Any] | None = None
        self.month_rows: list[dict[str, Any]] = []
        self.day_rows: list[list[Any]] = []
        # burner ignitions per day (refreshed daily) and the counter at midnight
        self._ignitions: dict[date, float] = {}
        self._ign_midnight: tuple[date | None, float | None] = (None, None)
        self._ign_day: date | None = None
        self._hours: dict[date, float] = {}
        self._hours_day: date | None = None
        # boiler insights (refreshed daily)
        self._boiler_day: tuple[Any, ...] | None = None
        self._boiler_sensors: dict[str, float | None] = {}
        self.boiler_view: dict[str, Any] | None = None
        # Twin: the same for the log wood part
        self._wood_day: tuple[Any, ...] | None = None
        self.wood_view: dict[str, Any] | None = None

    # --- every run -------------------------------------------------------

    async def _async_update_data(self) -> dict[str, Any]:
        values = {
            role: value
            for role, unique_id in self.sources.items()
            if (value := self.history.value(unique_id)) is not None
        }
        today = dt_util.now().date()
        at_mid, at_prev, avg = await self._midnight_values()
        daily = await self._daily_values(today)
        await self._signature_values(today, daily)
        if avg is None and daily:  # no pellet counter (wood chips): last 14 days
            recent = [daily[d] for d in sorted(daily)[-AVG_DAYS:]]
            avg = sum(recent) / len(recent)
        # fuel per day in its unit: kg, or rm of log wood
        fuel = daily if self.kg_role else self._wood_daily() if self.wood else {}
        self.costs = await self._cost_values(today, fuel, values)
        active = self.deliveries.active if self.deliveries else []
        in_kg = self.signature_unit == "kg"
        self.signature_view = views.signature_view(
            self._signature, self._points, self.signature_unit,
            values.get("stock"), self._temps_ahead, today, self._shares,
        )  # fmt: skip
        if self.signature_view is not None:
            self.signature_view["estimated"] = self.signature_source == "fullload"
            self.signature_view["twin"] = self._twin_view()
        # per month: the fuel in kg (Twin: with the wood as pellets), else the heat
        # in kWh (heat meter, full-load hours)
        shown = daily if in_kg and not self._wood_kg else self._series
        self.month_rows = views.months(
            shown,
            self._signature,
            self._temps,
            self.costs.daily if self.costs else {},
            25,  # two years: the card pages back by twelve months
            self._wood_kg,
        )
        out = views.cost_values(self.costs, active, today) | compute(
            values, at_mid, at_prev, avg, today, daily,
            self._signature, self._temps_ahead, in_kg, self._shares,
        )  # fmt: skip
        if (total := values.get("consumption_total")) is not None:
            out["pellet_energy"] = round(total * PELLET_KWH_PER_KG, 1)
        out |= await self._ignition_values(today, values)
        out |= await self._boiler_values(today, values)
        # daily values of the consumption view: use, expected, temperature, ignitions
        self.day_rows = views.days(
            shown,
            self._signature,
            self._temps,
            self._ignitions,
            today,
            self._wood_kg,
        )
        out |= views.extra_values(
            today,
            fuel,
            out.get("pellets_today"),
            active,
            self.month_rows,
            (self.signature_view or {}).get("forecast"),
            self.fuel_unit is not None,
        )
        if "consumption_total" in self.sources and out.get("pellets_today") is None:
            # right after a start today's use is not known yet: no month sum
            # without it (it would drop and rise again)
            out.pop("used_month", None)
        if self.wood:
            # heating season from July: the wood of this winter
            season = date(today.year if today.month >= 7 else today.year - 1, 7, 1)
            out["wood_season"] = round(
                sum(v for d, v in fuel.items() if d >= season), 1
            )
        return out

    async def _ignition_values(
        self, today: date, values: dict[str, float]
    ) -> dict[str, Any]:
        """Burner ignitions today, yesterday, per day and full-load hours per ignition."""
        unique_id = self.sources.get("ignitions")
        if not unique_id:
            return {}
        if self._ign_day != today:
            counter = await self.history.daily(unique_id, HISTORY_DAYS, "max")
            self._ignitions = daily_consumption(sorted(counter.items()))
            self._ign_day = today
        day, at_mid = self._ign_midnight
        if day != today or at_mid is None:
            at_mid, _prev, _avg = await self.history.midnight_values(unique_id, 1)
            self._ign_midnight = (today, at_mid)
        now = values.get("ignitions")
        out: dict[str, Any] = {
            "ignitions_today": max(now - at_mid, 0.0)
            if now is not None and at_mid is not None
            else None,
            "ignitions_yesterday": self._ignitions.get(today - timedelta(days=1)),
        }
        found = _starts(self._ignitions, await self._fullload_hours(today) or {}, today)
        out["ignitions_avg"] = found["ignitions"]
        if found["per_ignition"] is not None:
            out["fullload_per_ignition"] = found["per_ignition"]
        return out

    async def _boiler_values(
        self, today: date, values: dict[str, float]
    ) -> dict[str, Any]:
        """Boiler insights: utilisation, combustion while firing, service counters."""
        if self.history.unit(self.sources.get("fullload")) is not None:
            # again once the counters for the estimate are loaded
            per_hour = self._kg_per_hour(values)
            loaded = (per_hour is not None, "power_max" in values)
            if self._boiler_day != (key := (today, *loaded, self.wood_factor is None)):
                self._boiler_day = key
                self.boiler_view = await self._boiler_view(
                    today, "", self._ignitions, await self._pellet_estimate(per_hour)
                )
            self._service_hours(self.boiler_view, "", values)
        # Twin: the log wood part has its own counters
        if self.history.unit(self.sources.get("wood_fullload")) is not None:
            if self._wood_day != (key := (today, self.wood_factor is not None)):
                self._wood_day = key
                starts = await self._daily_counter("wood_ignitions", HISTORY_DAYS)
                self.wood_view = await self._boiler_view(
                    today, "wood_", starts, await self._wood_estimate()
                )
                hours = await self._daily_counter("wood_fullload", AVG_DAYS + 2)
                self.wood_view |= _starts(starts, hours, today)
            self._service_hours(self.wood_view, "wood_", values)
        return self._boiler_sensors

    def _kg_per_hour(self, values: dict[str, float]) -> float | None:
        """Pellets per full-load hour, from the two counters since commissioning."""
        kg, count = values.get("consumption_total"), values.get("fullload")
        if not kg or not count:
            return None
        hours = count * _HOURS.get(self.history.unit(self.sources["fullload"]) or "", 1)
        return kg / hours if hours >= MIN_COUNTED_HOURS else None

    async def _pellet_estimate(self, per_hour: float | None) -> dict[datetime, float]:
        """Full-load hours per hour from the pellets used."""
        if per_hour is None:
            return {}
        rows = await self.history.hourly(
            self.sources.get("consumption_total"), BOILER_DAYS
        )
        return {
            at: min(kg / per_hour, 1.0) for at, kg in boiler.increments(rows).items()
        }

    async def _wood_estimate(self) -> dict[datetime, float]:
        """Twin: full-load hours of the log wood per hour from the heat meter."""
        factor = self.wood_factor
        if factor is None or not factor.kwh_per_kg:
            return {}
        heat, kg = [
            boiler.increments(
                await self.history.hourly(self.sources.get(role), BOILER_DAYS)
            )
            for role in ("energy_total", "consumption_total")
        ]
        return boiler.wood_estimate(heat, kg, factor.kwh_per_kg, factor.kg_per_hour)

    async def _heat(
        self, part: str, hours: dict[date, float]
    ) -> tuple[dict[date, float], dict[date, float], bool]:
        """Heat per day (kWh) of a boiler part, of both parts, and if calculated.

        Measured by the heat meter; a Twin has one for both parts, there the
        pellets tell how much of it is theirs. Without a meter from the
        full-load hours and the nominal power.
        """
        unique_id = self.sources.get("energy_total")
        meter: dict[date, float] = {}
        if self.history.unit(unique_id) == "kWh":
            meter = daily_consumption(
                sorted(
                    (await self.history.daily(unique_id, BOILER_DAYS, "state")).items()
                )
            )
        if "wood_fullload" in self.sources:
            if self.wood_factor is None:
                return {}, {}, True
            per_kg = self.wood_factor.kwh_per_kg or twin.PELLET_HEAT_KWH_PER_KG
            if meter:
                days = meter.keys() & self._daily.keys()
                total = {d: meter[d] for d in days}
                wood = {d: max(meter[d] - self._daily[d] * per_kg, 0.0) for d in days}
            else:
                wood = {d: kg * per_kg for d, kg in self._wood_kg.items()}
                total = {d: v + self._daily[d] * per_kg for d, v in wood.items()}
            pellets = {d: total[d] - wood[d] for d in wood}
            return (wood if part else pellets), total, True
        power = self.history.value(self.sources.get("power_max"))
        if meter or not power or "consumption_total" in self.sources:
            return meter, {}, False
        return {d: h * power for d, h in hours.items()}, {}, True

    async def _daily_counter(self, role: str, days: int) -> dict[date, float]:
        """What a counter counted per day; full-load counters in hours."""
        unique_id = self.sources.get(role)
        counter = await self.history.daily(unique_id, days, "max")
        factor = _HOURS.get(self.history.unit(unique_id) or "", 1.0)
        return {
            d: v * factor for d, v in daily_consumption(sorted(counter.items())).items()
        }

    async def _hourly_mean(self, role: str, part: str) -> dict[datetime, float]:
        """Hourly means of a flue gas value.

        Both parts of a Twin show the same sensor: the log wood part also uses
        what the pellet part recorded.
        """
        out: dict[datetime, float] = {}
        for key in dict.fromkeys((role, part + role)):
            out |= dict(
                await self.history.hourly(self.sources.get(key), BOILER_DAYS, "mean")
            )
        return out

    async def _boiler_view(
        self,
        today: date,
        part: str,
        ignitions: dict[date, float],
        estimate: dict[datetime, float],
    ) -> dict[str, Any]:
        """Insights of the boiler, or of one part of a Twin ("wood_"), for the day."""
        unique_id = self.sources[f"{part}fullload"]
        per_unit = _HOURS.get(self.history.unit(unique_id) or "", 1.0)
        rows = await self.history.hourly(unique_id, BOILER_DAYS)
        measured = boiler.hourly_load(rows, per_unit)
        # hours without a record: estimated from the other counters
        estimated = boiler.fill_gaps(rows, per_unit, measured, estimate)
        load = measured | estimated
        hours = boiler.daily_hours(load)
        heat, heat_total, calculated = await self._heat(part, hours)
        per_kg = None
        if part and self.wood_factor:
            per_kg = self.wood_factor.kwh_per_kg or twin.PELLET_HEAT_KWH_PER_KG
        flue = await self._hourly_mean("flue_gas", part)
        o2 = await self._hourly_mean("oxygen", part)
        meter = await self.history.daily(
            self.sources.get(f"{part}el_energy"), BOILER_DAYS, "state"
        )
        electric = daily_consumption(sorted(meter.items()))
        since = {}
        for role in ("maint_hours", "clean_hours"):
            # the daily minimum drops on the very day of the reset
            counter = await self.history.daily(
                self.sources.get(part + role), HISTORY_DAYS, "min"
            )
            since[role] = boiler.last_reset(counter)
        recent = [at for at in load if (today - at.date()).days <= 30]
        year_ago = [at for at in load if 365 <= (today - at.date()).days <= 395]
        first = min(load).date() if load else None
        year = [at for at in load if (today - at.date()).days < 365]
        before = [
            at for at in year if at in estimated and (not rows or at <= rows[0][0])
        ]
        if not part:  # the sensors take only what was measured
            fired = [at for at in measured if (today - at.date()).days <= 30]
            self._boiler_sensors = {
                "boiler_load": _mean_load(measured, fired),
                "flue_operating": _weighted(flue, measured, fired),
                "o2_operating": _weighted(o2, measured, fired),
            }
        return {
            "months": boiler.months(
                load, flue, o2, ignitions, electric, heat, heat_total, estimated
            )[-25:],
            "load_estimated": not boiler.mostly_measured(recent, estimated),
            "year_estimated": not boiler.mostly_measured(year, estimated)
            and bool(before),
            # stoked by hand: other values matter than for an automatic boiler
            "wood": is_wood_value(unique_id),
            "heat_calculated": calculated,
            **boiler.heat_figures(heat, heat_total, hours, per_kg, today),
            "load": _mean_load(load, recent),
            "flue": _weighted(flue, load, recent),
            "flue_prev": _weighted(flue, load, year_ago),
            "o2": _weighted(o2, load, recent),
            "year_hours": round(
                boiler.counted_hours(rows, per_unit, today - timedelta(days=365))
                + sum(estimated[at] for at in before),
                0,
            )
            if load
            else None,
            # recorded for less than a year: the first day
            "hours_since": first.isoformat()
            if first and (today - first).days < 360
            else None,
            "electric": round(
                sum(v for d, v in electric.items() if (today - d).days <= 30), 1
            )
            if electric
            else None,
            "maint_since": since["maint_hours"].isoformat()
            if since["maint_hours"]
            else None,
            "clean_since": since["clean_hours"].isoformat()
            if since["clean_hours"]
            else None,
        }

    def _service_hours(
        self, view: dict[str, Any] | None, part: str, values: dict[str, float]
    ) -> None:
        """Current counters of the boiler (h), refreshed on every run."""
        if view is None:
            return

        def hours(role: str) -> float | None:
            value = values.get(part + role)
            unit = self.history.unit(self.sources.get(part + role))
            factor = _HOURS.get(unit or "h", 1.0)
            return round(value * factor, 1) if value is not None else None

        view["fullload_total"] = hours("fullload")
        view["maint_hours"] = hours("maint_hours")
        view["clean_hours"] = hours("clean_hours")
        view["maint_used"] = values.get(f"{part}maint_used")

    async def _fullload_hours(self, today: date) -> dict[date, float] | None:
        """Full-load hours per day (h), cached for the day."""
        unique_id = self.sources.get("fullload")
        unit = self.history.unit(unique_id)
        if not unique_id or unit is None:
            return None
        if self._hours_day != today:
            counter = await self.history.daily(unique_id, AVG_DAYS + 2, "max")
            factor = _HOURS.get(unit, 1.0)
            self._hours = {
                d: v * factor
                for d, v in daily_consumption(sorted(counter.items())).items()
            }
            self._hours_day = today
        return self._hours

    def wood_kwh_per_rm(self) -> float:
        """Heat the boiler makes from one rm of the chosen wood type."""
        wood_type = self.hass.data.get(WOOD_TYPE_DATA, {}).get(
            self.entry_id, WOOD_DEFAULT
        )
        return (
            WOOD_KWH_PER_RM.get(wood_type, WOOD_KWH_PER_RM[WOOD_DEFAULT])
            * WOOD_EFFICIENCY
        )

    def _wood_daily(self) -> dict[date, float]:
        """Log wood per day (rm) from the heat per day."""
        per_rm = self.wood_kwh_per_rm()
        return {day: heat / per_rm for day, heat in self._series.items()}

    async def _midnight_values(self) -> tuple[float | None, float | None, float | None]:
        """Counter at midnight and before, average per day; at most hourly."""
        cached_at, values = self._midnight
        midnight = dt_util.start_of_local_day()
        if (
            cached_at > max(dt_util.utcnow() - timedelta(hours=1), midnight)
            and values[0] is not None
        ):
            return values
        values = await self.history.midnight_values(
            self.sources.get("consumption_total"), AVG_DAYS
        )
        self._midnight = (dt_util.utcnow(), values)
        return values

    # --- once a day --------------------------------------------------------

    async def _daily_values(self, today: date) -> dict[date, float]:
        """Pellets per day of the last two years (the second for comparisons)."""
        if self._daily_day != today:
            counter = await self.history.daily(
                self.sources.get(self.kg_role) if self.kg_role else None,
                HISTORY_DAYS,
                "max",
            )
            self._daily = daily_consumption(sorted(counter.items()))
            self._daily_day = today
        return self._daily

    async def _signature_values(self, today: date, daily: dict[date, float]) -> None:
        """Learn the energy signature of the last year; expected temperatures ahead."""
        if self._signature_day == today:
            return
        self._signature_day = today
        if not any(r in self.sources for r in CONSUMPTION_ROLES):
            return
        if self.signature_source == "energy_total":
            meter = await self.history.daily(
                self.sources.get("energy_total"), HISTORY_DAYS, "state"
            )
            daily = daily_consumption(sorted(meter.items()))
        elif self.signature_source == "fullload":
            fullload = await self._daily_fullload()
            if fullload is None:
                self._signature_day = None  # the states are not loaded yet: next run
                return
            daily = fullload
        if self.twin and not self._wood_loaded():
            self._signature_day = None  # keeps the values of yesterday until then
            return
        # two years of heat for the monthly view (kg sources use the daily fuel);
        # also without outside temperature (log wood in rm, consumption view)
        self._series = daily
        if not self.outside:
            return
        temps: dict[date, float] = {}
        for unique_id in self.outside:  # the one with the longest history
            # two years: the consumption view pages back a year
            found = await self.history.daily(unique_id, HISTORY_DAYS, "mean")
            if len(found) > len(temps):
                temps = found
        start = today - timedelta(days=SIGNATURE_DAYS)
        if self.twin:
            await self._convert_wood(daily, temps, start)
            # learn only from days on which both counters are known
            if self._wood_kg:
                daily = {d: self._series[d] for d in self._wood_kg}
        days = {
            day: (temps[day], used)
            for day, used in daily.items()
            if day in temps and day >= start
        }
        if self._wood_kg:
            days = twin.signature_days(
                {d: used for d, (_t, used) in days.items()},
                {d: t for d, (t, _used) in days.items()},
            )
            self._signature = twin.fit_means(days, today)
        elif self._wood_unknown:
            self._signature = None
        else:
            self._signature = fit(days, today)
        self._temps = temps
        self._points = views.signature_points(days) if self._signature else []
        horizon = TWIN_HORIZON_DAYS if self._wood_kg else HORIZON_DAYS
        self._temps_ahead = (
            expected_temperatures(temps, today, horizon)
            if self._signature and temps
            else None
        )
        self._shares = (
            twin.pellet_shares(
                {d: used for d, used in self._daily.items() if d in self._wood_kg},
                self._wood_kg,
                today,
                horizon,
            )
            if self._wood_kg
            else None
        )
        recent = [t for day, t in temps.items() if day >= today - timedelta(days=14)]
        self._collect = {
            "days": len(days),
            "heating_days": sum(1 for t, _ in days.values() if t < HEATING_BELOW),
            # heating season: the last two weeks were mostly cold
            "season": bool(recent) and sum(recent) / len(recent) < HEATING_BELOW,
        }

    def _wood_loaded(self) -> bool:
        """Whether the hours of the wood part have a state (not right after startup)."""
        unique_id = self.sources["wood_fullload"]
        return (
            not self.history.enabled(unique_id)
            or self.history.value(unique_id) is not None
        )

    async def _convert_wood(
        self, kg: dict[date, float], temps: dict[date, float], start: date
    ) -> None:
        """Twin: add the log wood, converted to kg of pellets, to the series.

        Without a factor the pellets stay alone.
        """
        unique_id = self.sources["wood_fullload"]
        self._wood_kg = {}
        self._wood_unknown = False
        if not self.history.enabled(unique_id):
            return
        per_unit = _HOURS.get(self.history.unit(unique_id) or "s", 1.0)
        counter = await self.history.daily(unique_id, HISTORY_DAYS, "max")
        hours = {
            day: used * per_unit
            for day, used in daily_consumption(sorted(counter.items())).items()
        }
        meter = await self.history.daily(
            self.sources.get("energy_total"), HISTORY_DAYS, "state"
        )
        heat = daily_consumption(sorted(meter.items()))

        def last_year(series: dict[date, float]) -> dict[date, float]:
            return {day: value for day, value in series.items() if day >= start}

        if is_esh(unique_id) and (
            found := twin.wood_from_heat(kg, hours, heat)
        ):  # its full-load hours do not tell the heat
            self.wood_factor, self._wood_kg = found
            self._series = {d: used + self._wood_kg.get(d, 0) for d, used in kg.items()}
            return
        self.wood_factor = twin.wood_factor(
            last_year(kg),
            last_year(hours),
            temps,
            last_year(heat),
            self.history.value(power := self.sources.get("wood_power_max")),
        )
        if not any(hours.values()):
            return
        if self.wood_factor is None:
            self._wood_unknown = True
            if self.history.enabled(power):  # not loaded yet: next run
                self._signature_day = None
            return
        self._wood_kg = twin.wood_as_pellets(kg, hours, heat, self.wood_factor)
        self._series = {d: used + self._wood_kg.get(d, 0.0) for d, used in kg.items()}

    def _twin_view(self) -> dict[str, Any] | None:
        """How the log wood of a Twin was converted (explanation in the card)."""
        if not self._wood_kg or self.wood_factor is None:
            return None
        return {
            "factor": round(self.wood_factor.kg_per_hour, 2),
            "source": self.wood_factor.source,
            "window": twin.SIGNATURE_WINDOW,
        }

    async def _daily_fullload(self) -> dict[date, float] | None:
        """Heat per day from the full-load hours times the nominal power (estimated).

        Without the nominal power the full-load hours themselves (h per day).
        None while unit or nominal power are not loaded yet (right after startup).
        """
        unique_id = self.sources.get("fullload")
        unit = self.history.unit(unique_id)
        power = self.history.value(self.sources.get("power_max"))
        if unit is None or (self.signature_unit == "kWh" and not power):
            return None
        counter = await self.history.daily(unique_id, HISTORY_DAYS, "max")
        factor = _HOURS.get(unit, 1.0) * (
            power if self.signature_unit == "kWh" else 1.0
        )
        return {
            day: used * factor
            for day, used in daily_consumption(sorted(counter.items())).items()
        }

    async def _cost_values(
        self, today: date, daily: dict[date, float], values: dict[str, float]
    ) -> Costs | None:
        """Search for new deliveries (once a day) and cost the pellets burnt."""
        if self.deliveries is None or self.fuel_unit is None:
            return None
        await self.deliveries.async_load()
        if self._scanned != today and "stock" in self.sources:
            first = self._scanned is None
            levels = await self.history.hourly(
                self.sources["stock"], SCAN_ALL_DAYS if first else SCAN_RECENT_DAYS
            )
            found = new_deliveries(
                detect_jumps(levels, values.get("stock_max")), self.deliveries.items
            )
            await self.deliveries.async_add_detected(found, today)
            if first:
                self._start_stock = _level_before(levels, min(daily, default=today))
            self._scanned = today
        return fifo_costs(self.deliveries.active, daily, self._start_stock)

    # --- on request ----------------------------------------------------------

    async def async_rescan(self) -> int:
        """Search the whole history again; deleted detected deliveries come back.

        Returns how many deliveries were added or restored.
        """
        if self.deliveries is None or "stock" not in self.sources:
            return 0
        await self.deliveries.async_load()
        levels = await self.history.hourly(self.sources["stock"], SCAN_ALL_DAYS)
        jumps = detect_jumps(levels, self.history.value(self.sources.get("stock_max")))
        restored = 0
        for day, _kg in jumps:
            for d in self.deliveries.items:
                if d.source == "ignored" and abs((d.date - day).days) <= 1:
                    d.source = "detected"
                    restored += 1
        found = new_deliveries(jumps, self.deliveries.items)
        await self.deliveries.async_add_detected(found, dt_util.now().date())
        await self.deliveries.async_save()
        await self.async_refresh()
        return restored + len(found)

    def status(self) -> dict[str, Any]:
        """Why there is no signature yet, and when there will be one."""
        return views.status(
            self.missing,
            self._collect,
            self.signature_view is not None,
            dt_util.now().date(),
        )

    def view(self) -> dict[str, Any]:
        """Everything the analytics tab of the card shows."""
        return {
            "status": self.status(),
            "unit": self.signature_unit,
            # learned from the full-load hours: the heat is estimated, not measured
            "estimated": self.signature_source == "fullload",
            # Twin: use and signature are pellets plus converted log wood
            "twin": self._twin_view(),
            "currency": self.currency,
            "signature": self.signature_view,
            "months": self.month_rows,
            # [day, use, expected, mean temperature, ignitions] per day, oldest first
            "days": self.day_rows,
            # views shown before there is data ("collecting data")
            "has_use": self.signature_source is not None,
            "has_boiler": "fullload" in self.sources or "wood_fullload" in self.sources,
            "boiler": self.boiler_view
            | {
                "ignitions": (self.data or {}).get("ignitions_avg"),
                "per_ignition": (self.data or {}).get("fullload_per_ignition"),
            }
            if self.boiler_view
            else None,
            # Twin: the log wood part, for the switch in the boiler view
            "boiler_wood": self.wood_view,
            # for the pellets saved by burning wood
            "pellet_price": self.costs.price_per_kg
            if self.costs and self.kg_role
            else None,
            # costs and deliveries need a fuel counter in kg (not log wood)
            "deliveries": [
                d.as_dict() | {"price_per_kg": d.price_per_kg}
                for d in self.deliveries.items
            ]
            if self.deliveries and self.fuel_unit
            else None,
            # unit of deliveries and costs: kg (pellets, wood chips) or rm (log wood)
            "fuel_unit": self.fuel_unit,
            # wood chips are bought in srm: the card offers that unit
            "fuel_source": self.kg_role,
            "kwh_per_rm": round(self.wood_kwh_per_rm(), 1) if self.wood else None,
            "costs_estimated": bool(self.costs and self.costs.estimated),
        }


def _starts(
    ignitions: dict[date, float], hours: dict[date, float], today: date
) -> dict[str, float | None]:
    """Ignitions per day and full-load hours per ignition of the last days.

    Long burns mean few starts per heat; only days on which both counters were
    recorded count for the hours.
    """
    recent = [d for d in ignitions if today - timedelta(days=AVG_DAYS) <= d < today]
    both = [d for d in recent if d in hours]
    starts = sum(ignitions[d] for d in both)
    return {
        "ignitions": sum(ignitions[d] for d in recent) / len(recent)
        if recent
        else None,
        "per_ignition": sum(hours[d] for d in both) / starts if starts else None,
    }


def _mean_load(load: dict[datetime, float], hours: list[datetime]) -> float | None:
    """Utilisation in % over the given hours."""
    return round(100 * sum(load[at] for at in hours) / len(hours), 1) if hours else None


def _weighted(
    values: dict[datetime, float], load: dict[datetime, float], hours: list[datetime]
) -> float | None:
    """Mean of a value over the firing hours, weighted by the full-load share."""
    num = den = 0.0
    for at in hours:
        share = load[at]
        if share >= boiler.OPERATING and (v := values.get(at)) is not None:
            num += v * share
            den += share
    return round(num / den, 1) if den >= 1 else None


# full-load hours needed to tell the pellets per hour
MIN_COUNTED_HOURS = 50

# unit of the full-load counter -> hours
_HOURS = {"s": 1 / 3600, "min": 1 / 60, "h": 1.0, "d": 24.0}


def _level_before(levels: list[tuple[datetime, float]], day: date) -> float:
    """Store level at the start of a day (pellets of unknown price)."""
    before = [v for when, v in levels if when.date() < day]
    if before:
        return before[-1]
    return levels[0][1] if levels else 0.0
