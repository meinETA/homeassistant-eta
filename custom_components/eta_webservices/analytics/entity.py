"""Sensors of the "Auswertung" device and their creation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    PERCENTAGE,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from ..const import FLOAT_DICT, STABLE_ID, SWITCHES_DICT, TEXT_DICT  # noqa: TID252
from ..utils import create_device_info  # noqa: TID252
from .const import ANALYTICS, ANALYTICS_DATA, CONSUMPTION_ROLES, DEVICE_NAMES, KG_ROLES
from .coordinator import EtaAnalyticsCoordinator
from .sources import (
    find_sources,
    is_log_wood,
    missing_sources,
    outside_candidates,
    terminal_language,
)


@dataclass(frozen=True)
class Spec:
    """One computed value."""

    key: str
    needs: tuple[str, ...]
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    precision: int | None = None
    options: tuple[str, ...] | None = None
    # at least one of these roles is needed as well
    any_of: tuple[str, ...] = ()
    # also for a log wood boiler (fuel in rm from the heat) / only for it
    wood: bool = False
    only_wood: bool = False
    # sum that starts again each "day" or "month" (state class total, last_reset)
    resets: str | None = None


SPECS = (
    Spec("ash_fill", ("ash_used", "ash_limit"), PERCENTAGE, None, SensorStateClass.MEASUREMENT, 0),
    Spec("ash_days", ("ash_used", "ash_limit"), "d", SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT, 0),
    Spec("ash_date", ("ash_used", "ash_limit"), None, SensorDeviceClass.DATE),
    Spec("pellets_today", ("consumption_total",), "kg", SensorDeviceClass.WEIGHT, SensorStateClass.TOTAL_INCREASING, 1),
    Spec("pellets_yesterday", ("consumption_total",), "kg", SensorDeviceClass.WEIGHT, SensorStateClass.MEASUREMENT, 1),
    Spec("pellets_avg", ("consumption_total",), "kg/d", None, SensorStateClass.MEASUREMENT, 1),
    Spec("silo_days", ("stock", "consumption_total"), "d", SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT, 0),
    Spec("silo_date", ("stock", "consumption_total"), None, SensorDeviceClass.DATE),
    Spec("method", ("consumption_total",), None, SensorDeviceClass.ENUM, options=("signature", "seasonal", "average")),
    # units of slope and base load follow the source: kg (pellets) or kWh (heat)
    Spec("signature_balance", ("outside",), UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, 1, any_of=CONSUMPTION_ROLES),
    Spec("signature_slope", ("outside",), "{unit}/°C", None, SensorStateClass.MEASUREMENT, 2, any_of=CONSUMPTION_ROLES),
    Spec("signature_base", ("outside",), "{unit}/d", None, SensorStateClass.MEASUREMENT, 1, any_of=CONSUMPTION_ROLES),
    # costs of the fuel burnt (first in, first out), from the entered delivery prices;
    # with a fuel counter in kg (pellets, or wood chips via the ash box counter)
    Spec("cost_month", (), "{currency}", SensorDeviceClass.MONETARY, None, 2, any_of=KG_ROLES, wood=True),
    Spec("cost_year", (), "{currency}", SensorDeviceClass.MONETARY, None, 2, any_of=KG_ROLES, wood=True),
    Spec("price_avg", (), "{currency}/{fuel}", None, SensorStateClass.MEASUREMENT, 3, any_of=KG_ROLES, wood=True),
    Spec("stock_value", (), "{currency}", SensorDeviceClass.MONETARY, None, 0, any_of=KG_ROLES, wood=True),
    Spec("last_delivery", (), None, SensorDeviceClass.DATE, any_of=KG_ROLES, wood=True),
    Spec("used_month", (), "{fuel}", SensorDeviceClass.WEIGHT, SensorStateClass.TOTAL, 1, any_of=KG_ROLES, wood=True, resets="month"),
    Spec("wood_season", (), "rm", None, SensorStateClass.TOTAL_INCREASING, 1, only_wood=True),
    Spec("signature_deviation", ("outside",), PERCENTAGE, None, SensorStateClass.MEASUREMENT, 0, any_of=CONSUMPTION_ROLES),
    Spec("signature_r2", ("outside",), None, None, SensorStateClass.MEASUREMENT, 2, any_of=CONSUMPTION_ROLES),
    # burner ignitions: few per day with long burns are efficient
    Spec("ignitions_today", ("ignitions",), None, None, SensorStateClass.TOTAL, 0, resets="day"),
    # pellets as fuel energy, e.g. as a gas source of the energy dashboard
    Spec("pellet_energy", ("consumption_total",), "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 0),
    Spec("ignitions_yesterday", ("ignitions",), None, None, SensorStateClass.MEASUREMENT, 0),
    Spec("ignitions_avg", ("ignitions",), None, None, SensorStateClass.MEASUREMENT, 1),
    Spec("fullload_per_ignition", ("ignitions", "fullload"), "h", SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT, 2),
    # boiler insights over the last 30 days; combustion only while firing
    Spec("boiler_load", ("fullload",), PERCENTAGE, None, SensorStateClass.MEASUREMENT, 1),
    Spec("flue_operating", ("fullload", "flue_gas"), UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, 0),
    Spec("o2_operating", ("fullload", "oxygen"), PERCENTAGE, None, SensorStateClass.MEASUREMENT, 1),
)  # fmt: skip


class EtaAnalyticsSensor(CoordinatorEntity[EtaAnalyticsCoordinator], SensorEntity):
    """One computed value on the "Auswertung" device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EtaAnalyticsCoordinator, spec: Spec) -> None:
        """Create the sensor for one spec."""
        super().__init__(coordinator)
        config = coordinator.config
        host = config.get(CONF_HOST, "")
        stable = config.get(STABLE_ID) or host.replace(".", "_")
        self._key = spec.key
        self._resets = spec.resets
        self._attr_unique_id = f"eta_{stable}_{ANALYTICS}_{spec.key}"
        self._attr_translation_key = f"analytics_{spec.key}"
        unit = (
            spec.unit.format(
                unit=coordinator.signature_unit,
                currency=coordinator.currency,
                fuel=coordinator.fuel_unit or "kg",
            )
            if spec.unit
            else None
        )
        self._attr_native_unit_of_measurement = unit
        # wood in rm is no weight
        weight = spec.device_class == SensorDeviceClass.WEIGHT
        self._attr_device_class = None if weight and unit == "rm" else spec.device_class
        self._attr_state_class = spec.state_class
        self._attr_suggested_display_precision = spec.precision
        if spec.options:
            self._attr_options = list(spec.options)
        # fixed identifier (German name), shown name in the terminal language
        self._attr_device_info = create_device_info(
            host,
            config.get(CONF_PORT, ""),
            DEVICE_NAMES["de"],
            config.get(CONF_NAME),
            display_name=coordinator.device_name,
        )

    async def async_added_to_hass(self) -> None:
        """Recompute once the source values are loaded after startup."""
        await super().async_added_to_hass()

        async def _later(_now: datetime) -> None:
            await self.coordinator.async_request_refresh()

        self.async_on_remove(async_call_later(self.hass, 60, _later))

    @property
    def last_reset(self) -> datetime | None:
        """Start of the current day or month for sums that start again."""
        if self._resets is None:
            return None
        start = dt_util.start_of_local_day()
        return start.replace(day=1) if self._resets == "month" else start

    @property
    def native_value(self) -> Any:
        """Return the computed value, None while unknown."""
        return (self.coordinator.data or {}).get(self._key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Details of the value (e.g. amount and price of the last delivery)."""
        return ((self.coordinator.data or {}).get("_attrs") or {}).get(self._key)


def _specs_for(sources: dict[str, str], wood: bool = False) -> list[Spec]:
    """Sensors whose inputs are there; log wood adds the wood sensors."""
    out = []
    for s in SPECS:
        if s.only_wood:
            if wood:
                out.append(s)
            continue
        needs = all(role in sources for role in s.needs)
        any_of = not s.any_of or any(role in sources for role in s.any_of)
        if needs and (any_of or (s.wood and wood)):
            out.append(s)
    return out


async def async_create_analytics(
    hass: HomeAssistant, config: dict, unique_ids: list[str], entry_id: str = ""
) -> list[SensorEntity]:
    """Create the computed sensors whose inputs are selected."""
    stable = config.get(STABLE_ID) or str(config.get(CONF_HOST, "")).replace(".", "_")
    sources = find_sources(unique_ids, stable)
    # log wood: wood in rm needs the heat in kWh (heat meter, or full-load hours x power)
    wood = is_log_wood(unique_ids, stable) and (
        "energy_total" in sources or ("fullload" in sources and "power_max" in sources)
    )
    specs = _specs_for(sources, wood)
    if not specs:
        return []
    coordinator = EtaAnalyticsCoordinator(
        hass, config, sources, outside_candidates(unique_ids, stable), entry_id, wood
    )
    coordinator.missing = missing_sources(config, stable)
    names = [
        info.get("friendly_name", "")
        for key in (FLOAT_DICT, TEXT_DICT, SWITCHES_DICT)
        for info in (config.get(key) or {}).values()
    ]
    coordinator.device_name = DEVICE_NAMES[terminal_language(names)]
    await coordinator.async_refresh()
    if entry_id:
        hass.data.setdefault(ANALYTICS_DATA, {})[entry_id] = coordinator
    return [EtaAnalyticsSensor(coordinator, spec) for spec in specs]
