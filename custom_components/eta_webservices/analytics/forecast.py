"""Daily consumption, forecasts of store and ash box, the basic computed values."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .const import HORIZON_DAYS, SEASON_MIN_DAYS
from .signature import Signature, days_until_empty


def daily_consumption(rows: list[tuple[date, float]]) -> dict[date, float]:
    """Consumption per day from the counter value at the end of each day.

    A counter set back to zero (e.g. ash box emptied) counts from zero that day.
    """
    by_day = dict(rows)
    out: dict[date, float] = {}
    for day, value in by_day.items():
        prev = by_day.get(day - timedelta(days=1))
        if prev is None:
            continue
        if value >= prev:
            out[day] = value - prev
        elif value < prev * 0.5:  # reset: what was counted since
            out[day] = value
    return out


def forecast_days(
    remaining: float,
    avg: float | None,
    daily: dict[date, float] | None,
    today: date,
) -> tuple[float | None, str | None]:
    """Days until `remaining` kg are used up, and the method used.

    With most of a year recorded, every coming day uses the consumption of the
    same day last year, scaled by how the last 14 days compare to the same 14
    days last year (mild or cold winter); the scaling fades out after about a
    month. Otherwise the 14-day average.
    """
    if remaining <= 0:
        return 0, "average" if not daily else "seasonal"
    if daily:
        base = today - timedelta(days=365)
        year = [daily.get(base + timedelta(days=k)) for k in range(365)]
        known = [v for v in year if v is not None]
        if len(known) >= SEASON_MIN_DAYS:
            fill = sum(known) / len(known)
            curve = [fill if v is None else v for v in year]
            recent = [daily.get(today - timedelta(days=k)) for k in range(1, 15)]
            before = [daily.get(base - timedelta(days=k)) for k in range(1, 15)]
            factor = 1.0
            if None not in recent and None not in before and sum(before) >= 5:
                factor = min(max(sum(recent) / sum(before), 0.3), 3.0)
            left = remaining
            for k in range(HORIZON_DAYS):
                # the recent trend holds for about a month, then fades to last year
                weight = min(max((90 - k) / 60, 0.0), 1.0)
                left -= curve[k % 365] * (1 + (factor - 1) * weight)
                if left <= 0:
                    return k + 1, "seasonal"
    if avg and avg > 0:
        return remaining / avg, "average"
    return None, None


def compute(
    values: dict[str, float],
    at_midnight: float | None,
    at_prev_midnight: float | None,
    avg: float | None,
    today: date,
    daily: dict[date, float] | None = None,
    signature: Signature | None = None,
    temperatures: list[float | None] | None = None,
    signature_in_kg: bool = True,
    shares: list[float] | None = None,
) -> dict[str, Any]:
    """Derive all values from the current inputs and the counter history.

    With a usable energy signature and the expected outside temperatures the
    forecasts follow the signature; otherwise forecast_days decides. shares: see
    days_until_empty.
    """
    out: dict[str, Any] = {}
    if signature is not None:
        out["signature_balance"] = signature.balance
        out["signature_slope"] = round(signature.slope, 2)
        out["signature_base"] = round(signature.base, 1)
        out["signature_r2"] = round(signature.r2, 2)
    used, limit = values.get("ash_used"), values.get("ash_limit")
    total, stock = values.get("consumption_total"), values.get("stock")
    if used is not None and limit:
        out["ash_fill"] = round(used / limit * 100, 1)
    if total is not None and at_midnight is not None:
        out["pellets_today"] = round(max(total - at_midnight, 0.0), 1)
    if at_midnight is not None and at_prev_midnight is not None:
        out["pellets_yesterday"] = round(max(at_midnight - at_prev_midnight, 0.0), 1)
    if avg is not None:
        out["pellets_avg"] = round(avg, 1)
    for key, remaining in (
        ("ash", limit - used if used is not None and limit else None),
        ("silo", stock),
    ):
        if remaining is None:
            continue
        days, method = None, None
        if signature is not None and temperatures and signature_in_kg:
            days = days_until_empty(
                signature, max(remaining, 0.0), temperatures, shares
            )
            method = "signature" if days is not None else None
        if days is None:
            days, method = forecast_days(max(remaining, 0.0), avg, daily, today)
        if days is not None:
            out[f"{key}_days"] = round(days)
            out[f"{key}_date"] = today + timedelta(days=round(days))
            out["method"] = method
    return out
