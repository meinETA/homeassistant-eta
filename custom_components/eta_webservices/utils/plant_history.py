"""History of the plant's values for the button "Upload plant data with history".

Reads the long-term statistics Home Assistant keeps of the ETA entities, so the
analytics can be checked against real plants. The values are named by their ETA
uri; entity ids and names stay in Home Assistant.

Boiler, store, outside temperature and buffer: one value per hour, the maximum
of counters and the mean of everything else, for two years. All other values:
minimum, mean and maximum per day. The most useful values come first, so a very
large plant or a slow system loses the least important ones ("without" names
them, and every value that has no history).

Layout: {"version", "created", "time_zone", "days", "series", "states", "without"}
  series:  {"uri", "role", "unit", "now", "period", "start", "values": {kind: [...]}}
           start is a timestamp (hour) or a local date (day), null marks a gap
  states:  {"uri", "role", "changes": [[timestamp, text], ...]} of the last days
  without: {"uri", "role", "unit", "now", "reason"}
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import gzip
import json
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..analytics.const import SOURCES  # noqa: TID252
from ..const import (  # noqa: TID252
    FLOAT_DICT,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
    WRITABLE_DICT,
)
from ..topology import (  # noqa: TID252
    ROLES,
    block_type_for_object,
    discovered_ids,
    parse_unique_id,
)

HISTORY_VERSION = 1
HISTORY_DAYS = 2 * 365 + 16
# texts (operating state of the boiler) are only kept as long as the recorder does
STATE_DAYS = 10
# compressed size of all series; the server takes 5 MB including the raw data
MAX_BYTES = 3_000_000
# stop reading after this time (small systems with a large database)
MAX_SECONDS = 120

HOUR = 3600
# roles that count up: the hourly maximum, not the mean
_COUNTERS = frozenset(
    {
        "ash_used",
        "consumption_total",
        "energy_total",
        "fullload",
        "ignitions",
        "maint_hours",
        "clean_hours",
        "maint_used",
        "el_energy",
    }
)
_HOURLY_BLOCKS = ("boiler", "silo", "system", "buffer")
_ANALYTICS_ROLES = {(block, role) for block, roles in SOURCES.items() for role in roles}

# reasons in "without"
NOT_SELECTED = "not_selected"
DISABLED = "disabled"
NO_STATISTICS = "no_statistics"
SKIPPED = "skipped"

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Value:
    """One ETA value: an entity, or only known from the discovery."""

    uri: str
    block: str
    role: str | None
    entity_id: str | None = None
    disabled: bool = False
    text: bool = False
    name: str = ""

    @property
    def analytics(self) -> bool:
        return (self.block, self.role) in _ANALYTICS_ROLES

    @property
    def hourly(self) -> bool:
        return self.block in _HOURLY_BLOCKS

    @property
    def rank(self) -> tuple[int, str]:
        """Most useful first."""
        if self.analytics:
            return 0, self.uri
        if self.hourly:
            return 1 + _HOURLY_BLOCKS.index(self.block), self.uri
        return (5 if self.role else 6), self.uri


def _value(uri: str, **known: Any) -> _Value | None:
    parts = uri.strip("/").split("/")
    if len(parts) != 5:
        return None
    block = block_type_for_object(parts[1]) or "unknown"
    role = dict(ROLES.get(block, ())).get("/".join(parts[2:]))
    return _Value(uri="/" + "/".join(parts), block=block, role=role, **known)


def _find_values(
    hass: HomeAssistant, entry: ConfigEntry
) -> tuple[list[_Value], list[_Value]]:
    """Entities of the plant and the analytics inputs without an entity."""
    conf = {**entry.data, **entry.options}
    stable = conf.get(STABLE_ID) or str(conf.get("host", "")).replace(".", "_")
    infos: dict[str, dict[str, Any]] = {}
    for key in (WRITABLE_DICT, SWITCHES_DICT, TEXT_DICT, FLOAT_DICT):
        infos.update(conf.get(key) or {})

    def uri_of(unique_id: str) -> str | None:
        if url := infos.get(unique_id, {}).get("url"):
            return str(url)
        parsed = parse_unique_id(unique_id, stable, writable=True)
        return "/" + "/".join(parsed) if parsed else None

    entities: dict[str, _Value] = {}
    for reg in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        uri = uri_of(reg.unique_id)
        if uri is None or reg.domain not in ("sensor", "number", "switch"):
            continue
        value = _value(
            uri,
            entity_id=reg.entity_id,
            disabled=reg.disabled_by is not None,
            text=reg.unique_id in (conf.get(TEXT_DICT) or {}),
            name=str(infos.get(reg.unique_id, {}).get("friendly_name", "")),
        )
        # a writable value may have a sensor too: only that one has statistics
        if value and (uri not in entities or reg.domain == "sensor"):
            entities[uri] = value

    known = {value.uri for value in entities.values()}
    missing: dict[str, _Value] = {}
    for unique_id in discovered_ids(conf):
        uri = uri_of(unique_id)
        value = uri and _value(
            uri, name=str(infos.get(unique_id, {}).get("friendly_name", ""))
        )
        if value and value.analytics and value.uri not in known:
            missing[value.uri] = value
    return sorted(entities.values(), key=lambda v: v.rank), sorted(
        missing.values(), key=lambda v: v.rank
    )


def _number(value: Any) -> float | int | None:
    if value is None:
        return None
    value = round(float(value), 3)
    return int(value) if value.is_integer() else value


def hourly_series(rows: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    """One value per hour from the first to the last row, None for gaps."""
    start, end = int(rows[0]["start"]), int(rows[-1]["start"])
    values: list[Any] = [None] * ((end - start) // HOUR + 1)
    for row in rows:
        values[(int(row["start"]) - start) // HOUR] = _number(row.get(kind))
    return {"period": "hour", "start": start, "values": {kind: values}}


def daily_series(rows: list[dict[str, Any]], kinds: list[str]) -> dict[str, Any]:
    """One value per local day from the first to the last row, None for gaps."""
    days: dict[date, dict[str, Any]] = {
        dt_util.as_local(dt_util.utc_from_timestamp(row["start"])).date(): row
        for row in rows
    }
    first, last = min(days), max(days)
    span = [first + timedelta(days=k) for k in range((last - first).days + 1)]
    return {
        "period": "day",
        "start": first.isoformat(),
        "values": {
            kind: [_number(days.get(day, {}).get(kind)) for day in span]
            for kind in kinds
        },
    }


def _read_series(
    hass: HomeAssistant, value: _Value, start: datetime, end: datetime
) -> tuple[dict[str, Any], int] | None:
    """Statistics of one entity and their compressed size (runs in the recorder)."""
    from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
        statistics_during_period,
    )

    assert value.entity_id is not None
    kinds: set[Any] = {"min", "mean", "max", "state"}
    rows: list[Any] = statistics_during_period(
        hass,
        start,
        end,
        {value.entity_id},
        "hour" if value.hourly else "day",
        None,
        kinds,
    ).get(value.entity_id, [])
    # energy counters have a state, all others minimum, mean and maximum
    found = [k for k in ("min", "mean", "max", "state") if any(
        row.get(k) is not None for row in rows
    )]  # fmt: skip
    if not found:
        return None
    if value.hourly:
        wanted = ("max", "state") if value.role in _COUNTERS else ("mean", "state")
        kind = next((k for k in wanted if k in found), found[0])
        series = hourly_series(rows, kind)
    else:
        series = daily_series(rows, found)
    return series, len(gzip.compress(json.dumps(series).encode(), 6))


def _read_states(
    hass: HomeAssistant, entity_id: str, start: datetime
) -> list[list[Any]]:
    """Changes of a text entity (runs in the recorder)."""
    from homeassistant.components.recorder.history import (  # noqa: PLC0415
        state_changes_during_period,
    )

    states = state_changes_during_period(
        hass, start, None, entity_id, no_attributes=True
    ).get(entity_id, [])
    return [[int(s.last_changed.timestamp()), s.state] for s in states]


async def async_collect_history(
    hass: HomeAssistant, entry: ConfigEntry
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Read the history of a plant.

    :return: the history as uploaded, and a summary for the notification:
        {"count", "first", "last", "missing"}; missing holds the names of the
        analytics inputs without history
    """
    try:
        from homeassistant.components.recorder import get_instance  # noqa: PLC0415

        recorder = get_instance(hass)
    except (ImportError, KeyError):  # Home Assistant without recorder
        recorder = None
    entities, not_selected = _find_values(hass, entry)
    midnight = dt_util.start_of_local_day()
    start, end = midnight - timedelta(days=HISTORY_DAYS), dt_util.utcnow()
    series: list[dict[str, Any]] = []
    states: list[dict[str, Any]] = []
    without: list[dict[str, Any]] = []
    missing: list[str] = []
    size = 0
    deadline = time.monotonic() + MAX_SECONDS

    def describe(value: _Value) -> dict[str, Any]:
        state = hass.states.get(value.entity_id) if value.entity_id else None
        return {
            "uri": value.uri,
            "role": value.role,
            "unit": state.attributes.get("unit_of_measurement") if state else None,
            "now": state.state if state else None,
        }

    def leave_out(value: _Value, reason: str) -> None:
        without.append({**describe(value), "reason": reason})
        if value.analytics:
            missing.append(value.name or value.uri)

    for value in entities:
        if recorder is None:
            leave_out(value, NO_STATISTICS)
            continue
        if value.text:
            if value.block == "boiler" and value.role and not value.disabled:
                changes = await recorder.async_add_executor_job(
                    _read_states, hass, value.entity_id, end - timedelta(days=STATE_DAYS)
                )  # fmt: skip
                states.append(
                    {"uri": value.uri, "role": value.role, "changes": changes}
                )
            if value.analytics:  # a counter the terminal only gives as text
                leave_out(value, DISABLED if value.disabled else NO_STATISTICS)
            continue
        if size >= MAX_BYTES or time.monotonic() > deadline:
            leave_out(value, SKIPPED)
            continue
        result = await recorder.async_add_executor_job(
            _read_series, hass, value, start, end
        )
        if result is None:
            leave_out(value, DISABLED if value.disabled else NO_STATISTICS)
        elif size + result[1] > MAX_BYTES:
            leave_out(value, SKIPPED)
        else:
            size += result[1]
            series.append({**describe(value), **result[0]})
    for value in not_selected:
        leave_out(value, NOT_SELECTED)

    _LOGGER.debug(
        "History: %d series (%d bytes), %d without", len(series), size, len(without)
    )
    history = {
        "version": HISTORY_VERSION,
        "created": end.isoformat(timespec="seconds"),
        "time_zone": hass.config.time_zone,
        "days": HISTORY_DAYS,
        "series": series,
        "states": states,
        "without": without,
    }
    firsts = [_first_day(s) for s in series]
    return history, {
        "count": len(series),
        "first": min(firsts) if firsts else None,
        "last": midnight.date(),
        "missing": missing,
    }


def _first_day(series: dict[str, Any]) -> date:
    if series["period"] == "day":
        return date.fromisoformat(series["start"])
    return dt_util.as_local(dt_util.utc_from_timestamp(series["start"])).date()
