"""Boiler insights: utilisation, combustion, burner starts, service counters.

Everything comes from the long-term statistics the boiler's counters leave in
Home Assistant: the full-load hours per hour tell when and how hard the boiler
fired, the flue gas temperature and residual oxygen are averaged over exactly
those hours (weighted by the full-load share), so stand-by hours do not count.
"""

from __future__ import annotations

from collections.abc import Container
from datetime import date, datetime
from itertools import pairwise
from typing import Any

# an hour counts as burner operation from 6 minutes of full-load equivalent
OPERATING = 0.1
# a day counts as a burning day from this many full-load hours
BURNING_DAY = 0.5
# months with more estimated hours than this share are marked
ESTIMATED_SHARE = 0.1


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


def increments(rows: list[tuple[datetime, float]]) -> dict[datetime, float]:
    """What a counter counted in each hour, without gaps and resets."""
    return {
        at: value - prev
        for (prev_at, prev), (at, value) in pairwise(rows)
        if (at - prev_at).total_seconds() == 3600 and value >= prev
    }


def wood_estimate(
    heat: dict[datetime, float],
    kg: dict[datetime, float],
    kwh_per_kg: float,
    kg_per_hour: float,
) -> dict[datetime, float]:
    """Twin: full-load hours of the log wood from what the heat meter adds.

    Heat reaches the meter later than the pellets are counted, so the sum is
    taken per day and only its course from the single hours.
    """
    days: dict[date, dict[datetime, float]] = {}
    for at in heat.keys() & kg.keys():
        days.setdefault(at.date(), {})[at] = heat[at] / kwh_per_kg - kg[at]
    out: dict[datetime, float] = {}
    for hours in days.values():
        burnt = max(sum(hours.values()), 0.0)
        positive = sum(v for v in hours.values() if v > 0)
        for at, v in hours.items():
            share = max(v, 0.0) * burnt / positive if positive else 0.0
            out[at] = min(share / kg_per_hour, 1.0)
    return out


def fill_gaps(
    rows: list[tuple[datetime, float]],
    hours_per_unit: float,
    load: dict[datetime, float],
    estimate: dict[datetime, float],
) -> dict[datetime, float]:
    """Estimated full-load hours for the hours without a record.

    The counter goes on while it is not recorded: within a gap the estimate is
    scaled to what the counter says afterwards.
    """
    out = {at: v for at, v in estimate.items() if at not in load}
    missing = sorted(out)
    i = 0
    for (prev_at, prev), (at, value) in pairwise(rows):
        if at in load:
            continue
        while i < len(missing) and missing[i] <= prev_at:
            i += 1
        first = i
        while i < len(missing) and missing[i] <= at:
            i += 1
        gap = missing[first:i]
        total = sum(out[k] for k in gap)
        if total and value >= prev:
            scale = (value - prev) * hours_per_unit / total
            for k in gap:
                out[k] = min(out[k] * scale, 1.0)
    return out


def mostly_measured(hours: list[datetime], estimated: Container[datetime]) -> bool:
    """Whether only a small part of the hours is estimated."""
    return sum(1 for at in hours if at in estimated) <= ESTIMATED_SHARE * len(hours)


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
    heat: dict[date, float] | None = None,
    heat_total: dict[date, float] | None = None,
    estimated: Container[datetime] = (),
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
                "est": 0,
                "burn": 0,
                "q": 0.0,
                "qt": 0.0,
                "qd": 0,
            },
        )

    for at, share in load.items():
        m = month(at.strftime("%Y-%m"))
        m["est"] += at in estimated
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
    for day, hours in daily_hours(load).items():
        month(day.strftime("%Y-%m"))["burn"] += hours >= BURNING_DAY
    for day, kwh in (heat or {}).items():
        m = month(day.strftime("%Y-%m"))
        m["q"] += kwh
        m["qt"] += (heat_total or {}).get(day, 0.0)
        m["qd"] += 1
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
                "burn_days": m["burn"] if m["h"] else None,
                "heat": round(m["q"], 0) if m["qd"] else None,
                # Twin: part of the heat of both boilers (%)
                "share": round(100 * m["q"] / m["qt"], 0) if m["qt"] > 0 else None,
                "estimated": m["est"] > ESTIMATED_SHARE * m["h"],
            }
        )
    return out


def daily_hours(load: dict[datetime, float]) -> dict[date, float]:
    """Full-load hours per day."""
    out: dict[date, float] = {}
    for at, share in load.items():
        out[at.date()] = out.get(at.date(), 0.0) + share
    return out


def heat_figures(
    heat: dict[date, float],
    total: dict[date, float],
    hours: dict[date, float],
    kwh_per_kg: float | None,
    today: date,
) -> dict[str, Any]:
    """Heat of the last twelve months: share of a Twin, pellets saved, per fire."""

    def last_year(series: dict[date, float]) -> dict[date, float]:
        return {d: v for d, v in series.items() if (today - d).days <= 365}

    heat, total = last_year(heat), last_year(total)
    if not heat:
        return {"year_heat": None}
    both = sum(total.values())
    burning = [d for d in heat if hours.get(d, 0.0) >= BURNING_DAY]
    first = min(heat)
    return {
        "year_heat": round(sum(heat.values()), 0),
        "heat_since": first.isoformat() if (today - first).days < 360 else None,
        "year_share": round(100 * sum(heat.values()) / both, 0) if both else None,
        "saved_kg": round(sum(heat.values()) / kwh_per_kg, 0) if kwh_per_kg else None,
        "year_burn_days": len(burning),
        "heat_per_day": round(
            sum(v for d, v in heat.items() if d in hours) / len(burning), 0
        )
        if burning
        else None,
    }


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
