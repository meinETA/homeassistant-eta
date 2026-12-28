"""Reading the selected values and their long-term statistics (recorder)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..const import DOMAIN  # noqa: TID252


def _local(start: Any) -> datetime:
    """Start of a statistics row as local time (rows carry a timestamp)."""
    if isinstance(start, (int, float)):
        start = dt_util.utc_from_timestamp(start)
    return dt_util.as_local(start)


class History:
    """States and statistics of the plant's entities, looked up by unique_id."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Reader for one plant."""
        self.hass = hass
        self._ids: dict[str, str] = {}

    def entity_id(self, unique_id: str | None) -> str | None:
        """Entity of a unique_id ("_writable" twins are numbers); cached once found."""
        if not unique_id:
            return None
        reg = er.async_get(self.hass)
        cached = self._ids.get(unique_id)
        if cached and reg.async_get(cached) is not None:  # still there (not renamed)
            return cached
        domains = (
            ("number", "sensor") if unique_id.endswith("_writable") else ("sensor",)
        )
        for domain in domains:
            if entity_id := reg.async_get_entity_id(domain, DOMAIN, unique_id):
                self._ids[unique_id] = entity_id
                return entity_id
        return None

    def enabled(self, unique_id: str | None) -> bool:
        """Whether the value has an entity that is not disabled."""
        entity_id = self.entity_id(unique_id)
        entry = entity_id and er.async_get(self.hass).async_get(entity_id)
        return bool(entry) and entry.disabled_by is None

    def value(self, unique_id: str | None) -> float | None:
        """Current numeric state, None if missing or not a number."""
        entity_id = self.entity_id(unique_id)
        state = entity_id and self.hass.states.get(entity_id)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

    def unit(self, unique_id: str | None) -> str | None:
        """Unit of measurement of an entity's current state."""
        entity_id = self.entity_id(unique_id)
        state = entity_id and self.hass.states.get(entity_id)
        return state.attributes.get("unit_of_measurement") if state else None

    async def stats(
        self,
        entity_id: str,
        start: datetime,
        end: datetime,
        period: str = "hour",
        kind: str = "max",
    ) -> list[dict[str, Any]]:
        """Statistics rows that have `kind` (max, mean or state); [] without recorder."""
        try:
            from homeassistant.components.recorder import get_instance  # noqa: PLC0415
            from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
                statistics_during_period,
            )

            result = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                start,
                end,
                {entity_id},
                period,
                None,
                {"max", "min"} if kind == "max" else {kind},
            )
        except Exception:  # noqa: BLE001 - recorder missing or not ready
            return []
        return [r for r in result.get(entity_id, []) if r.get(kind) is not None]

    async def counter_at(self, entity_id: str, when: datetime) -> float | None:
        """Counter value at a point in time from the hourly statistics."""
        rows = await self.stats(entity_id, when - timedelta(hours=1), when)
        return rows[-1]["max"] if rows else None

    async def daily(
        self, unique_id: str | None, days: int, kind: str
    ) -> dict[date, float]:
        """One value per day of the last days up to today's midnight."""
        entity_id = self.entity_id(unique_id)
        if not entity_id:
            return {}
        midnight = dt_util.start_of_local_day()
        rows = await self.stats(
            entity_id, midnight - timedelta(days=days), midnight, "day", kind
        )
        # the recorder rounds the end up to a full day: leave out the running one
        today = midnight.date()
        return {
            day: row[kind]
            for row in rows
            if (day := _local(row["start"]).date()) < today
        }

    async def hourly(
        self, unique_id: str | None, days: int, kind: str = "max"
    ) -> list[tuple[datetime, float]]:
        """Hourly maximum (or mean) of the last days until now, oldest first."""
        entity_id = self.entity_id(unique_id)
        if not entity_id:
            return []
        midnight = dt_util.start_of_local_day()
        rows = await self.stats(
            entity_id, midnight - timedelta(days=days), dt_util.utcnow(), "hour", kind
        )
        return [(_local(row["start"]), row[kind]) for row in rows]

    async def midnight_values(
        self, unique_id: str | None, avg_days: int
    ) -> tuple[float | None, float | None, float | None]:
        """Counter at midnight, at the previous midnight and the average per day."""
        entity_id = self.entity_id(unique_id)
        if not entity_id:
            return None, None, None
        midnight = dt_util.start_of_local_day()
        at_mid = await self.counter_at(entity_id, midnight)
        if at_mid is None:
            # recorded only since today: count from the first value of the day
            today = await self.stats(entity_id, midnight, dt_util.utcnow())
            if today and today[0].get("min") is not None:
                at_mid = today[0]["min"]
        at_prev = await self.counter_at(entity_id, midnight - timedelta(days=1))
        # average over the last full days, or as many as recorded
        rows = await self.stats(
            entity_id, midnight - timedelta(days=avg_days), midnight
        )
        avg = None
        if rows and at_mid is not None:
            days = (midnight - _local(rows[0]["start"])).total_seconds() / 86400
            if days >= 1:
                avg = max(at_mid - rows[0]["max"], 0.0) / days
        return at_mid, at_prev, avg
