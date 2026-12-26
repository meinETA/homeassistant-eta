"""Boiler insights: utilisation, combustion, burner starts, service counters.

Everything comes from the long-term statistics the boiler's counters leave in
Home Assistant: the full-load hours per hour tell when and how hard the boiler
fired, the flue gas temperature and residual oxygen are averaged over exactly
those hours (weighted by the full-load share), so stand-by hours do not count.
"""

from __future__ import annotations

from datetime import date, datetime
from itertools import pairwise
from typing import Any

# an hour counts as burner operation from 6 minutes of full-load equivalent
OPERATING = 0.1


def hourly_load(
    rows: list[tuple[datetime, float]], hours_per_unit: float
) -> dict[datetime, float]:
    """Full-load hours burnt in each hour (0..1) from the hourly counter maximum."""
    out: dict[datetime, float] = {}
    for (prev_at, prev), (at, value) in pairwise(rows):
        if (at - prev_at).total_seconds() != 3600 or value < prev:
            continue  # gap or counter reset
        out[at] = min((value - prev) * hours_per_unit, 1.0)
    return out


def counted_hours(
    rows: list[tuple[datetime, float]], hours_per_unit: float, since: date
) -> float:
    """Full-load hours counted since a day, also while nothing was recorded."""
    return sum(
        (value - prev) * hours_per_unit
        for (_, prev), (at, value) in pairwise(rows)
        if at.date() > since and value >= prev
    )


def _calendar(keys: list[str]) -> list[str]:
    """All months ("YYYY-MM") from the first to the last one."""
    if not keys:
        return []
    (y0, m0), (y1, m1) = (map(int, key.split("-")) for key in (min(keys), max(keys)))
    return [
        f"{k // 12}-{k % 12 + 1:02d}" for k in range(y0 * 12 + m0 - 1, y1 * 12 + m1)
    ]


def months(
    load: dict[datetime, float],
    flue: dict[datetime, float],
    o2: dict[datetime, float],
    ignitions: dict[date, float],
    electric: dict[date, float],
) -> list[dict[str, Any]]:
    """Per month: utilisation, flue gas and O2 while firing, starts per day, power.

    Months without any record in between stay in the list, without values.
    """
    acc: dict[str, dict[str, float]] = {}

    def month(key: str) -> dict[str, float]:
        return acc.setdefault(
            key,
            {
                "h": 0,
                "fl": 0.0,
                "fg": 0.0,
                "fgw": 0.0,
                "o2": 0.0,
                "o2w": 0.0,
                "ig": 0.0,
                "igd": 0,
                "el": 0.0,
                "eld": 0,
            },
        )

    for at, share in load.items():
        m = month(at.strftime("%Y-%m"))
        m["h"] += 1
        m["fl"] += share
        if share >= OPERATING:
            if (t := flue.get(at)) is not None:
                m["fg"] += t * share
                m["fgw"] += share
            if (x := o2.get(at)) is not None:
                m["o2"] += x * share
                m["o2w"] += share
    for day, count in ignitions.items():
        m = month(day.strftime("%Y-%m"))
        m["ig"] += count
        m["igd"] += 1
    for day, kwh in electric.items():
        m = month(day.strftime("%Y-%m"))
        m["el"] += kwh
        m["eld"] += 1
    out = []
    for key in _calendar(list(acc)):
        m = month(key)
        out.append(
            {
                "month": key,
                "load": round(100 * m["fl"] / m["h"], 1) if m["h"] else None,
                "hours": round(m["fl"], 1) if m["h"] else None,
                "flue": round(m["fg"] / m["fgw"], 1) if m["fgw"] >= 1 else None,
                "o2": round(m["o2"] / m["o2w"], 1) if m["o2w"] >= 1 else None,
                "ignitions": round(m["ig"] / m["igd"], 1) if m["igd"] else None,
                "electric": round(m["el"], 1) if m["eld"] else None,
            }
        )
    return out


def last_reset(daily_min: dict[date, float]) -> date | None:
    """Day a counter was set back (service, cleaning), the latest one.

    Uses the daily minimum: it drops on the very day of the reset.
    """
    days = sorted(daily_min)
    found = None
    for prev, day in pairwise(days):
        if daily_min[day] < daily_min[prev] * 0.5:
            found = day
    return found
