"""What the analytics show: values of the sensors and data of the card's tab.

Pure functions on the computed state (no Home Assistant), one per view or value
group; a new view of the card is a new function here plus its part in the card.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .deliveries import Costs, Delivery
from .signature import (
    MIN_DAYS,
    MIN_HEATING_DAYS,
    Signature,
    days_range,
    days_until_empty,
)

# a month counts as complete (comparisons, last year) with this many days
FULL_MONTH_DAYS = 28


def signature_points(days: dict[date, tuple[float, float]]) -> list[list[Any]]:
    """Points of the energy signature chart: [day, temperature, consumption]."""
    return [
        [day.isoformat(), round(t, 1), round(used, 2)]
        for day, (t, used) in sorted(days.items())
    ]


def signature_view(
    signature: Signature | None,
    points: list[list[Any]],
    unit: str,
    stock: float | None,
    temperatures: list[float | None] | None,
    today: date,
    shares: list[float] | None = None,
) -> dict[str, Any] | None:
    """Points, curve and store forecast (with band) of the energy signature tab.

    shares (Twin): part of the pellets on each coming day; the forecast then also
    says how long the store lasts without any log wood ("only_pellets").
    """
    if signature is None:
        return None
    view: dict[str, Any] = {
        "unit": unit,
        "balance": signature.balance,
        "slope": round(signature.slope, 3),
        "base": round(signature.base, 3),
        "r2": round(signature.r2, 3),
        "sd": round(signature.sd, 3),
        "days": signature.days,
        "points": points,
    }
    if unit == "kg" and stock is not None and temperatures:
        days = days_until_empty(signature, max(stock, 0.0), temperatures, shares)
        band = days_range(signature, max(stock, 0.0), temperatures, shares)
        if days is not None:
            view["forecast"] = {
                "remaining": stock,
                "days": days,
                "date": (today + timedelta(days=days)).isoformat(),
                "early": (today + timedelta(days=band[0])).isoformat()
                if band
                else None,
                "late": (today + timedelta(days=band[1])).isoformat() if band else None,
            }
        if shares and "forecast" in view:
            alone = days_until_empty(signature, max(stock, 0.0), temperatures)
            if alone is not None:
                view["forecast"]["only_pellets"] = (
                    today + timedelta(days=alone)
                ).isoformat()
    return view


def months(
    daily: dict[date, float],
    signature: Signature | None,
    temps: dict[date, float],
    cost_daily: dict[date, float],
    count: int = 12,
    wood: dict[date, float] | None = None,
) -> list[dict[str, Any]]:
    """Consumption, consumption by the signature, temperature and costs per month.

    wood: part of the consumption that is converted log wood (Twin).

    Each month also carries last year's consumption and costs (complete months).
    """
    out: dict[str, dict[str, Any]] = {}
    for day, used in sorted(daily.items()):
        key = day.strftime("%Y-%m")
        m = out.setdefault(
            key,
            {
                "month": key,
                "used": 0.0,
                "expected": 0.0,
                "days": 0,
                "with_temp": 0,
                "with_expected": 0,
                "temp": 0.0,
                "cost": None,
                "wood": 0.0,
            },
        )
        m["used"] += used
        m["wood"] += (wood or {}).get(day, 0.0)
        m["days"] += 1
        if day in temps:
            m["temp"] += temps[day]
            m["with_temp"] += 1
            # a Twin's curve includes the wood: no comparison without its hours
            if signature is not None and (not wood or day in wood):
                m["with_expected"] += 1
                m["expected"] += max(signature.predict(temps[day]), 0.0)
        if day in cost_daily:
            m["cost"] = (m["cost"] or 0.0) + cost_daily[day]
    result = []
    for m in out.values():
        # by the signature only for months with (nearly) all days known
        expected = (
            m["expected"]
            if signature is not None and m["with_expected"] >= 0.9 * m["days"]
            else None
        )
        year, month = m["month"].split("-")
        prev = out.get(f"{int(year) - 1}-{month}")
        full = prev is not None and prev["days"] >= FULL_MONTH_DAYS
        result.append(
            {
                "month": m["month"],
                "used": round(m["used"], 1),
                "expected": round(expected, 1) if expected is not None else None,
                "cost": round(m["cost"], 2) if m["cost"] is not None else None,
                "days": m["days"],
                # mean outside temperature of the month (days with a value)
                "temp": round(m["temp"] / m["with_temp"], 1)
                if m["with_temp"]
                else None,
                "prev_used": round(prev["used"], 1) if full else None,
                "prev_cost": round(prev["cost"], 2)
                if full and prev["cost"] is not None
                else None,
            }
            | ({"wood": round(m["wood"], 1)} if wood else {})
        )
    return result[-count:]


def cost_values(
    costs: Costs | None, deliveries: list[Delivery], today: date
) -> dict[str, Any]:
    """Costs of this month and year, average price paid, value of the store."""
    if costs is None or (not costs.daily and costs.price_per_kg is None):
        return {}
    month = sum(
        v
        for d, v in costs.daily.items()
        if (d.year, d.month) == (today.year, today.month)
    )
    year = sum(v for d, v in costs.daily.items() if d.year == today.year)
    out: dict[str, Any] = {"cost_month": round(month, 2), "cost_year": round(year, 2)}
    # average price paid, weighted by amount
    priced = [d for d in deliveries if d.price is not None]
    if priced:
        out["price_avg"] = round(
            sum(d.price for d in priced) / sum(d.kg for d in priced), 3
        )
    if costs.stock_value is not None:
        out["stock_value"] = round(costs.stock_value)
    return out


def extra_values(
    today: date,
    daily: dict[date, float],
    today_used: float | None,
    deliveries: list[Delivery],
    month_rows: list[dict[str, Any]],
    forecast: dict[str, Any] | None,
    with_consumption: bool,
) -> dict[str, Any]:
    """Last delivery, consumption this month, deviation from the signature.

    Attributes of the sensors go under "_attrs" (key -> attributes).
    """
    extra: dict[str, Any] = {}
    attrs: dict[str, dict[str, Any]] = {}
    if deliveries:
        last = max(deliveries, key=lambda d: d.day)
        extra["last_delivery"] = last.date
        attrs["last_delivery"] = {
            "amount_kg": last.kg,
            "price": last.price,
            "price_per_t": round(last.price_per_kg * 1000, 2)
            if last.price_per_kg
            else None,
            "detected": last.source == "detected",
        }
    if with_consumption:
        month = sum(
            v
            for d, v in daily.items()
            if (d.year, d.month) == (today.year, today.month)
        )
        extra["used_month"] = round(month + (today_used or 0.0), 1)
    this_month = today.strftime("%Y-%m")
    complete = [
        m
        for m in month_rows
        if m["expected"] and m["days"] >= FULL_MONTH_DAYS and m["month"] != this_month
    ]
    if complete:
        m = complete[-1]
        extra["signature_deviation"] = round((m["used"] / m["expected"] - 1) * 100)
        attrs["signature_deviation"] = {
            "month": m["month"],
            "consumption": m["used"],
            "by_signature": m["expected"],
            "mean_temperature": m["temp"],
        }
    if forecast and forecast.get("early"):
        attrs["silo_date"] = {"earliest": forecast["early"], "latest": forecast["late"]}
    extra["_attrs"] = attrs
    return extra


def status(
    missing: dict[str, Any],
    collect: dict[str, Any],
    ready: bool,
    today: date,
) -> dict[str, Any]:
    """Why there is no signature yet, and when there will be one."""
    out: dict[str, Any] = dict(missing)
    if ready:
        out["state"] = "ready"
        return out
    if out["missing"] and any(m["role"] != "stock" for m in out["missing"]):
        out["state"] = "missing"
        return out
    days = collect.get("days", 0)
    heating = collect.get("heating_days", 0)
    out.update(days=days, heating_days=heating)
    need = max(MIN_DAYS - days, MIN_HEATING_DAYS - heating, 0)
    if need == 0:
        out["state"] = "low_fit"
    else:
        out["state"] = "collecting"
        if collect.get("season"):
            out["ready"] = (today + timedelta(days=need)).isoformat()
    return out


def days(
    used: dict[date, float],
    signature: Signature | None,
    temps: dict[date, float],
    ignitions: dict[date, float],
    today: date,
    wood: dict[date, float] | None = None,
) -> list[list[Any]]:
    """Every full day with a value: [day, use, expected, temperature, ignitions].

    Compact rows for the daily bars of the consumption view (two years). For a
    Twin the part of the use that is converted log wood follows as sixth value.
    """
    rows: list[list[Any]] = []
    for day in sorted(set(used) | set(ignitions)):
        if day >= today:
            continue
        temp = temps.get(day)
        expected = (
            signature.predict(temp)
            if signature is not None and temp is not None and (not wood or day in wood)
            else None
        )
        rows.append(
            [
                day.isoformat(),
                _round(used.get(day)),
                _round(expected),
                round(temp, 1) if temp is not None else None,
                ignitions.get(day),
                *([_round(wood.get(day))] if wood else []),
            ]
        )
    return rows


def _round(value: float | None) -> float | None:
    return round(value, 1) if value is not None else None
