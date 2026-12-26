"""Energy signature: daily consumption as a function of the outside temperature.

Below the balance point ("Heizgrenze") the consumption rises linearly with every
degree it is colder; above it only the base load (hot water, losses) remains:

    consumption(t) = base + slope * max(0, balance - t)

The three numbers are learned per plant from its own daily values by a
change-point regression: for every candidate balance point a weighted least
squares fit, the best one wins. Recent days weigh more, so the curve follows
changes (insulation, rooms no longer heated). Pure Python, no Home Assistant.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import math

# candidate balance points (°C)
BALANCE_MIN, BALANCE_MAX, BALANCE_STEP = 8.0, 22.0, 0.5
# taken when the days fit several balance points equally well (relative error)
BALANCE_USUAL, SAME_ERROR = 15.0, 1e-6
# a day counts half after this many days
HALF_LIFE_DAYS = 90
# at least this many days in total and below the balance point
MIN_DAYS = 21
MIN_HEATING_DAYS = 14
# below this the curve explains too little to forecast with
MIN_R2 = 0.5
# residuals beyond this many robust standard deviations are dropped once
OUTLIER_SIGMA = 3.0


@dataclass(frozen=True)
class Signature:
    """A learned curve and how well it fits."""

    base: float
    slope: float
    balance: float
    r2: float
    sd: float
    days: int

    def predict(self, temperature: float) -> float:
        """Consumption on a day with this mean outside temperature."""
        return self.base + self.slope * max(0.0, self.balance - temperature)


def _weighted_line(
    xs: list[float], ys: list[float], ws: list[float]
) -> tuple[float, float, float] | None:
    """Weighted least squares y = a + b * x; returns (a, b, sse)."""
    sw = sum(ws)
    if sw <= 0:
        return None
    mx = sum(w * x for w, x in zip(ws, xs, strict=True)) / sw
    my = sum(w * y for w, y in zip(ws, ys, strict=True)) / sw
    sxx = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs, strict=True))
    if sxx <= 0:
        return None
    sxy = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys, strict=True))
    b = sxy / sxx
    a = my - b * mx
    sse = sum(w * (y - a - b * x) ** 2 for w, x, y in zip(ws, xs, ys, strict=True))
    return a, b, sse


def _line_from_zero(
    xs: list[float], ys: list[float], ws: list[float]
) -> tuple[float, float, float] | None:
    """Weighted least squares y = b * x; returns (0, b, sse)."""
    sxx = sum(w * x * x for w, x in zip(ws, xs, strict=True))
    if sxx <= 0:
        return None
    b = sum(w * x * y for w, x, y in zip(ws, xs, ys, strict=True)) / sxx
    sse = sum(w * (y - b * x) ** 2 for w, x, y in zip(ws, xs, ys, strict=True))
    return 0.0, b, sse


def _best_fit(
    points: list[tuple[float, float, float]],
) -> tuple[float, float, float] | None:
    """(base, slope, balance) with the smallest weighted error.

    The base load is never negative. Without warm days every balance point above
    the warmest day describes the same line: then the most usual one is taken.
    """
    best: tuple[float, float, float, float] | None = None
    ts = [t for t, _, _ in points]
    ys = [y for _, y, _ in points]
    ws = [w for _, _, w in points]
    steps = round((BALANCE_MAX - BALANCE_MIN) / BALANCE_STEP)
    for i in range(steps + 1):
        balance = BALANCE_MIN + i * BALANCE_STEP
        xs = [max(0.0, balance - t) for t in ts]
        line = _weighted_line(xs, ys, ws)
        if line is not None and line[0] < 0:
            line = _line_from_zero(xs, ys, ws)
        if line is None:
            continue
        a, b, sse = line
        if best is None or sse < best[0] * (1 - SAME_ERROR):
            better = True
        else:
            better = sse <= best[0] * (1 + SAME_ERROR) and abs(
                balance - BALANCE_USUAL
            ) < abs(best[3] - BALANCE_USUAL)
        if better:
            best = (sse, a, b, balance)
    return best[1:] if best else None


def fit(days: dict[date, tuple[float, float]], today: date) -> Signature | None:
    """Learn the signature from {day: (mean outside temperature, consumption)}.

    Returns None while there are too few (heating) days or the curve explains
    too little of the consumption to be useful.
    """
    points = [
        (t, y, 0.5 ** ((today - day).days / HALF_LIFE_DAYS))
        for day, (t, y) in days.items()
        if day < today and y >= 0
    ]
    if len(points) < MIN_DAYS:
        return None
    first = _best_fit(points)
    if first is None:
        return None
    base, slope, balance = first
    # drop outliers (holidays, boiler off, counter jumps) once and fit again
    residuals = [y - base - slope * max(0.0, balance - t) for t, y, _ in points]
    mad = sorted(abs(r) for r in residuals)[len(residuals) // 2]
    if mad > 0:
        limit = OUTLIER_SIGMA * 1.4826 * mad
        kept = [p for p, r in zip(points, residuals, strict=True) if abs(r) <= limit]
        if len(kept) >= MIN_DAYS:
            points = kept
            refit = _best_fit(points)
            if refit is None:
                return None
            base, slope, balance = refit
    heating = sum(1 for t, _, _ in points if t < balance)
    if slope <= 0 or heating < MIN_HEATING_DAYS:
        return None
    sw = sum(w for _, _, w in points)
    mean = sum(w * y for _, y, w in points) / sw
    sst = sum(w * (y - mean) ** 2 for _, y, w in points)
    sse = sum(w * (y - base - slope * max(0.0, balance - t)) ** 2 for t, y, w in points)
    r2 = 1 - sse / sst if sst > 0 else 0.0
    if r2 < MIN_R2:
        return None
    return Signature(
        base=base,
        slope=slope,
        balance=balance,
        r2=r2,
        sd=math.sqrt(sse / sw),
        days=len(points),
    )


def expected_temperatures(
    temperatures: dict[date, float], today: date, horizon: int
) -> list[float | None]:
    """Mean outside temperature expected for today and the following days.

    Each day takes the temperature of the same day last year; days not recorded
    then use the mean of that calendar month over all recorded days, and
    without that the mean of the last 14 days.
    """
    by_month: dict[int, list[float]] = {}
    for day, t in temperatures.items():
        by_month.setdefault(day.month, []).append(t)
    month_mean = {m: sum(v) / len(v) for m, v in by_month.items()}
    recent = [
        t
        for k in range(1, 15)
        if (t := temperatures.get(today - timedelta(days=k))) is not None
    ]
    recent_mean = sum(recent) / len(recent) if recent else None
    out: list[float | None] = []
    for k in range(horizon):
        day = today + timedelta(days=k)
        t = temperatures.get(day - timedelta(days=365))
        if t is None:
            t = month_mean.get(day.month, recent_mean)
        out.append(t)
    return out


def days_until_empty(
    signature: Signature,
    remaining: float,
    temperatures: list[float | None],
    shares: list[float] | None = None,
) -> int | None:
    """Days until `remaining` is used up at the expected temperatures.

    shares: part of the consumption taken from the store on each coming day (a
    Twin burns log wood as well); without it the store covers everything.
    """
    if remaining <= 0:
        return 0
    return _days_scaled(signature, remaining, temperatures, 1.0, shares)


# below this share of the remaining amount the band does not shrink: the model
# itself is off by about this much (back-tests on real plants: ~10-15 %)
MODEL_ERROR = 0.1


def days_range(
    signature: Signature,
    remaining: float,
    temperatures: list[float | None],
    shares: list[float] | None = None,
) -> tuple[int, int] | None:
    """Earliest and latest day `remaining` is used up (about 90 % of the cases).

    Daily deviations from the curve (sd) partly cancel out over many days, so
    the band grows with the square root of the days; on top comes the error of
    the model itself.
    """
    days = days_until_empty(signature, remaining, temperatures, shares)
    if not days or remaining <= 0:
        return None
    rel = MODEL_ERROR + 1.64 * signature.sd * math.sqrt(days) / remaining
    rel = min(rel, 0.5)
    early = _days_scaled(signature, remaining, temperatures, 1 + rel, shares)
    late = _days_scaled(signature, remaining, temperatures, 1 - rel, shares)
    if early is None:
        return None
    return early, late if late is not None else len(temperatures)


def _days_scaled(
    signature: Signature,
    remaining: float,
    temperatures: list[float | None],
    factor: float,
    shares: list[float] | None = None,
) -> int | None:
    left = remaining
    for k, t in enumerate(temperatures):
        if t is None:
            return None
        left -= max(signature.predict(t), 0.0) * factor * (shares[k] if shares else 1.0)
        if left <= 0:
            return k + 1
    return None
