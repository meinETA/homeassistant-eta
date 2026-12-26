"""Constants of the analytics ("Auswertung")."""

from __future__ import annotations

from ..const import DOMAIN  # noqa: TID252

ANALYTICS = "analytics"
# entry_id -> analytics coordinator, for the analytics tab of the card
ANALYTICS_DATA = f"{DOMAIN}_analytics"
# device name in the language of the ETA terminal, like the other devices
DEVICE_NAMES = {"de": "Auswertung", "en": "Analytics"}
UPDATE_MINUTES = 5
# average consumption over this many full days
AVG_DAYS = 14
# seasonal forecast: needs most of the last year as daily consumption
SEASON_MIN_DAYS = 300
HORIZON_DAYS = 3 * 365
# a Twin burning mostly log wood empties the pellet store over many years
TWIN_HORIZON_DAYS = 10 * 365
# daily consumption is read for two years: the second is the comparison in the card
HISTORY_DAYS = 2 * 365 + 16
# the energy signature learns from the last year
SIGNATURE_DAYS = 365
# what the energy signature learns from, best first: pellets in kg (also gives
# the store forecast), else heat in kWh from the boiler's heat meter, else the
# fuel counted since the ash box was emptied (kg; wood chip boilers have no
# total counter), else the full-load hours times the nominal power (every ETA
# boiler counts them; estimated heat). The firing rate is no source: it keeps
# its value while the boiler is off.
CONSUMPTION_ROLES = ("consumption_total", "energy_total", "ash_used", "fullload")
# fuel counters in kg (consumption per day, costs, deliveries)
KG_ROLES = ("consumption_total", "ash_used")
# block type -> roles read from the plant
SOURCES = {
    "boiler": (
        "ash_used",
        "ash_limit",
        "consumption_total",
        "energy_total",
        "power_max",
        "fullload",
        "ignitions",
        "maint_hours",
        "clean_hours",
        "maint_used",
        "flue_gas",
        "oxygen",
        "el_energy",
    ),
    "silo": ("stock", "stock_warn", "stock_max"),
    "system": ("outside",),
}

# boiler insights: hourly statistics of a bit more than a year (comparison)
BOILER_DAYS = 400

# fuel energy of wood pellets (net calorific value, EN ISO 17225-2: >= 4.6)
PELLET_KWH_PER_KG = 4.8

# log wood: heat content per stacked cubic metre (air-dry, ~20 % water) and the
# share of it the boiler turns into heat; the full-load hours count that heat
WOOD_KWH_PER_RM = {"hardwood": 1900.0, "softwood": 1400.0, "mixed": 1650.0}
WOOD_DEFAULT = "mixed"
WOOD_EFFICIENCY = 0.9
# entry_id -> chosen wood type (select entity "Holzart")
WOOD_TYPE_DATA = f"{DOMAIN}_wood_type"
# log wood boilers: SH and eSH
ESH_OBJECT = "10921"
LOG_WOOD_OBJECTS = frozenset({"10391", ESH_OBJECT})
# a pellet unit makes them a Twin, which has a pellet counter: pellets -> log wood
TWIN_PAIRS = {"10401": "10391", "10891": ESH_OBJECT}
# roles of the log wood part of a Twin -> role of the block they come from; all
# other boiler roles come from the pellet part. The heat meter counts both parts.
TWIN_WOOD_ROLES = {
    "wood_fullload": "fullload",
    "wood_power_max": "power_max",
    "energy_total": "energy_total",
    "wood_ignitions": "ignitions",
    "wood_maint_hours": "maint_hours",
    "wood_clean_hours": "clean_hours",
    "wood_maint_used": "maint_used",
    "wood_flue_gas": "flue_gas",
    "wood_oxygen": "oxygen",
    "wood_el_energy": "el_energy",
}
