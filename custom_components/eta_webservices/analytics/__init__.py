"""Computed values of the plant ("ETA Auswertung").

Ash box, pellet consumption, the energy signature, forecasts of store and ash
box, deliveries and costs; plus the data of the card's analytics tab. The inputs
are ETA values the user selected (roles.json); the history comes from Home
Assistant's long-term statistics.

    const        constants and roles
    sources      which selected values feed the analytics, which are missing
    history      states and statistics from Home Assistant (recorder)
    signature    energy signature: change-point regression, forecast (pure)
    deliveries   delivery detection, costs first in first out (pure)
    forecast     daily consumption, store and ash box forecasts (pure)
    views        sensor values and card data, one function per view (pure)
    delivery_store  stored deliveries, repair asking for the price
    coordinator  runs it all every few minutes, daily work cached
    entity       the sensors of the "Auswertung" device
"""

from .const import ANALYTICS, ANALYTICS_DATA, CONSUMPTION_ROLES, DEVICE_NAMES
from .coordinator import EtaAnalyticsCoordinator
from .entity import SPECS, EtaAnalyticsSensor, Spec, async_create_analytics
from .forecast import compute, daily_consumption, forecast_days
from .sources import (
    find_sources,
    missing_sources,
    outside_candidates,
    terminal_language,
)

__all__ = [
    "ANALYTICS",
    "ANALYTICS_DATA",
    "CONSUMPTION_ROLES",
    "DEVICE_NAMES",
    "SPECS",
    "EtaAnalyticsCoordinator",
    "EtaAnalyticsSensor",
    "Spec",
    "async_create_analytics",
    "compute",
    "daily_consumption",
    "find_sources",
    "forecast_days",
    "missing_sources",
    "outside_candidates",
    "terminal_language",
]
