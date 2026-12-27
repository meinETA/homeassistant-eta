"""Twin boilers: one energy signature for pellets and log wood.

Pellets are counted in kg, of the log wood only the full-load hours are known.
The house needs the same heat at the same outside temperature, whichever fuel
is burnt. So the plant itself tells how many kg of pellets one full-load hour
of the wood part replaces: with the right factor, pellets plus converted wood
follow the outside temperature best.

Wood burns in bursts and the buffer carries the heat over the next days, so
everything is compared as means over several days. Pure Python, no Home Assistant.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
import math

from .signature import BALANCE_MAX, BALANCE_MIN, BALANCE_STEP, Signature, fit

# the signature uses means over this many days, the factor is learned over more
SIGNATURE_WINDOW = 7
FACTOR_WINDOW = 14
# a mean needs this share of its days
WINDOW_SHARE = 0.7
# days with the fuel needed to learn from it, and means in total
MIN_FUEL_DAYS = 10
MIN_WINDOWS = 45
# below this the curve explains too little to tell the fuels apart
MIN_R2 = 0.7
# heat from one kg of pellets: median of plants with a heat meter
PELLET_HEAT_KWH_PER_KG = 4.0
# hours x nominal power is more than the heat meters count: kWh per kg replaced
NOMINAL_KWH_PER_KG = 5.0
# a heat meter that says otherwise does not measure (only) this boiler
METER_KWH_PER_KG = (2.5, 5.5)
# kg per full-load hour that make sense: absolute, and relative to the nominal power
FACTOR_RANGE = (1.0, 40.0)
METER_RANGE = (0.3, 2.0)
LEARNED_RANGE = (0.5, 1.6)

METER, LEARNED, NOMINAL = "meter", "learned", "nominal"


@dataclass(frozen=True)
class WoodFactor:
    """kg of pellets one full-load hour of the wood part replaces."""

    kg_per_hour: float
    source: str
    # heat meter: what it counts per kg of pellets
    kwh_per_kg: float | None = None


def window_means(
    series: Sequence[dict[date, float]], days: int
) -> dict[date, tuple[float, ...]]:
    """Means over the last `days` days, for days on which every series has a value."""
    common = set(series[0]).intersection(*series[1:])
    out: dict[date, tuple[float, ...]] = {}
    for day in sorted(common):
        window = [d for k in range(days) if (d := day - timedelta(days=k)) in common]
        if len(window) >= WINDOW_SHARE * days:
            out[day] = tuple(sum(s[d] for d in window) / len(window) for s in series)
    return out


def _enough(kg: dict[date, float], hours: dict[date, float]) -> bool:
    both = kg.keys() & hours.keys()
    return (
        sum(1 for d in both if kg[d] > 0) >= MIN_FUEL_DAYS
        and sum(1 for d in both if hours[d] > 0) >= MIN_FUEL_DAYS
    )


def learn_factor(
    kg: dict[date, float], hours: dict[date, float], temps: dict[date, float]
) -> float | None:
    """The factor with which pellets and wood together follow the temperature best.

    For every candidate balance point the mix of the two fuels that correlates
    best with the degrees below it (closed form for two variables).
    """
    if not _enough(kg, hours):
        return None
    rows = list(window_means((kg, hours, temps), FACTOR_WINDOW).values())
    if len(rows) < MIN_WINDOWS:
        return None
    n = len(rows)
    mk, mh = sum(r[0] for r in rows) / n, sum(r[1] for r in rows) / n
    skk = sum((r[0] - mk) ** 2 for r in rows)
    shh = sum((r[1] - mh) ** 2 for r in rows)
    skh = sum((r[0] - mk) * (r[1] - mh) for r in rows)
    det = skk * shh - skh * skh
    if det <= 1e-9 * skk * shh:
        return None
    best: tuple[float, float] | None = None
    for i in range(round((BALANCE_MAX - BALANCE_MIN) / BALANCE_STEP) + 1):
        balance = BALANCE_MIN + i * BALANCE_STEP
        cold = [max(0.0, balance - r[2]) for r in rows]
        mx = sum(cold) / n
        sxx = sum((x - mx) ** 2 for x in cold)
        if sxx <= 0:
            continue
        skx = sum((r[0] - mk) * (x - mx) for r, x in zip(rows, cold, strict=True))
        shx = sum((r[1] - mh) * (x - mx) for r, x in zip(rows, cold, strict=True))
        a = (shh * skx - skh * shx) / det
        b = (skk * shx - skh * skx) / det
        r2 = (a * skx + b * shx) / sxx
        if a > 0 and b > 0 and (best is None or r2 > best[0]):
            best = r2, b / a
    return best[1] if best and best[0] >= MIN_R2 else None


def meter_factor(
    kg: dict[date, float], hours: dict[date, float], heat: dict[date, float]
) -> tuple[float, float] | None:
    """Factor and kWh per kg from a heat meter that counts both parts (kWh per day)."""
    rows = [
        r for r in window_means((kg, hours, heat), FACTOR_WINDOW).values() if r[2] > 0
    ]
    if sum(1 for d in hours.keys() & heat.keys() if hours[d] > 0) < MIN_FUEL_DAYS:
        return None
    if not any(r[0] for r in rows):  # only wood: the pellets' heat is typical
        burnt = sum(r[1] for r in rows)
        heat_sum = sum(r[2] for r in rows)
        if not burnt:
            return None
        return heat_sum / burnt / PELLET_HEAT_KWH_PER_KG, PELLET_HEAT_KWH_PER_KG
    if not _enough(kg, hours):
        return None
    skk = sum(r[0] * r[0] for r in rows)
    shh = sum(r[1] * r[1] for r in rows)
    skh = sum(r[0] * r[1] for r in rows)
    det = skk * shh - skh * skh
    if det <= 1e-9 * skk * shh:
        return None
    skq = sum(r[0] * r[2] for r in rows)
    shq = sum(r[1] * r[2] for r in rows)
    per_kg = (shh * skq - skh * shq) / det
    per_hour = (skk * shq - skh * skq) / det
    low, high = METER_KWH_PER_KG
    return (per_hour / per_kg, per_kg) if low <= per_kg <= high else None


def wood_factor(
    kg: dict[date, float],
    hours: dict[date, float],
    temps: dict[date, float],
    heat: dict[date, float],
    power: float | None,
) -> WoodFactor | None:
    """Best known factor: heat meter, learned from the house, nominal power (kW)."""
    nominal = power / NOMINAL_KWH_PER_KG if power else None
    metered, per_kg = meter_factor(kg, hours, heat) or (None, None)

    for source, factor, (low, high) in (
        (METER, metered, METER_RANGE),
        (LEARNED, learn_factor(kg, hours, temps), LEARNED_RANGE),
    ):
        if (
            factor is not None
            and FACTOR_RANGE[0] <= factor <= FACTOR_RANGE[1]
            and (nominal is None or low <= factor / nominal <= high)
        ):
            return WoodFactor(factor, source, per_kg if source == METER else None)
    return WoodFactor(nominal, NOMINAL) if nominal else None


def wood_from_heat(
    kg: dict[date, float], hours: dict[date, float], heat: dict[date, float]
) -> tuple[WoodFactor, dict[date, float]] | None:
    """Log wood as kg of pellets from the heat meter alone: factor and days.

    For boilers whose full-load hours do not follow the heat (eSH).
    """
    _, per_kg = meter_factor(kg, hours, heat) or (None, PELLET_HEAT_KWH_PER_KG)
    wood = {d: max(heat[d] / per_kg - kg[d], 0.0) for d in heat.keys() & kg.keys()}
    burnt = sum(h for d, h in hours.items() if d in wood)
    if not burnt or not any(wood.values()):
        return None
    per_hour = sum(w for d, w in wood.items() if d in hours) / burnt
    return WoodFactor(per_hour, METER, per_kg), wood


def wood_as_pellets(
    kg: dict[date, float],
    hours: dict[date, float],
    heat: dict[date, float],
    factor: WoodFactor,
) -> dict[date, float]:
    """Log wood per day as kg of pellets.

    Days without the full-load hours (recorded later, entity disabled for a
    while) take what the heat meter counted beyond the pellets.
    """
    out = {d: h * factor.kg_per_hour for d, h in hours.items() if d in kg}
    if factor.kwh_per_kg:
        for day in (heat.keys() & kg.keys()) - out.keys():
            out[day] = max(heat[day] / factor.kwh_per_kg - kg[day], 0.0)
    return out


def signature_days(
    used: dict[date, float], temps: dict[date, float]
) -> dict[date, tuple[float, float]]:
    """{day: (temperature, use)} as means over the last days, for the signature."""
    return {
        day: (t, y)
        for day, (y, t) in window_means((used, temps), SIGNATURE_WINDOW).items()
    }


def fit_means(days: dict[date, tuple[float, float]], today: date) -> Signature | None:
    """Signature of signature_days(); its scatter is that of a single day again."""
    found = fit(days, today)
    if found is None:
        return None
    return Signature(
        base=found.base,
        slope=found.slope,
        balance=found.balance,
        r2=found.r2,
        # the forecast adds the scatter up day by day; the means hide most of it
        sd=found.sd * math.sqrt(SIGNATURE_WINDOW),
        days=found.days,
    )


def pellet_shares(
    kg: dict[date, float], wood: dict[date, float], today: date, horizon: int
) -> list[float]:
    """Share of the pellets in the heat on the coming days, as in the last year.

    The coming month as in the last 30 days, later the same month last year;
    months without a value use the whole last year.
    """
    year = [d for d in kg if today - timedelta(days=365) <= d < today]

    def share(days: list[date]) -> float | None:
        pellets = sum(kg[d] for d in days)
        total = pellets + sum(wood.get(d, 0.0) for d in days)
        return pellets / total if total > 0 else None

    overall = share(year)
    if overall is None:
        overall = 1.0
    by_month = {m: share([d for d in year if d.month == m]) for m in range(1, 13)}
    recent = share([d for d in year if (today - d).days <= 30])
    out = []
    for k in range(horizon):
        value = recent if k < 30 else by_month[(today + timedelta(days=k)).month]
        out.append(overall if value is None else value)
    return out
