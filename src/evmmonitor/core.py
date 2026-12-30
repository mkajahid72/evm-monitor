"""Core numerical building blocks: earned schedule, trend slope, calendar."""

from __future__ import annotations

import calendar
import math
from datetime import date, timedelta
from typing import Sequence

import numpy as np

from .models import PERIOD_UNITS, InputError


def earned_schedule(ev: float, times: Sequence[float], pv: Sequence[float]) -> float:
    """Return the earned schedule ES for an earned value ``ev``.

    ES is the point on the time axis at which the cumulative planned value
    equals the current earned value.  With ``C`` the last point of the curve
    whose planned value does not exceed ``ev``::

        ES = t_C + (EV - PV_C) / (PV_{C+1} - PV_C) * (t_{C+1} - t_C)

    Args:
        ev: Cumulative earned value.
        times: Strictly increasing time points of the planned-value curve.
        pv: Cumulative planned value at each time point (non-decreasing).

    Returns:
        ES in the units of ``times``.  If ``ev`` is at or above the final
        planned value, the earliest time at which the curve reaches its final
        value is returned (ES is capped at the planned finish).
    """
    t = np.asarray(times, dtype=float)
    p = np.asarray(pv, dtype=float)
    if t.ndim != 1 or t.shape != p.shape or t.size == 0:
        raise InputError("earned_schedule: times and pv must be 1-D sequences of equal, non-zero length")
    if np.any(np.diff(t) <= 0):
        raise InputError("earned_schedule: times must be strictly increasing")
    if np.any(np.diff(p) < 0):
        raise InputError("earned_schedule: planned value must be non-decreasing")
    if ev >= p[-1]:
        first = int(np.argmax(p >= p[-1]))
        return float(t[first])
    if ev < p[0]:
        return float(t[0])
    c = int(np.searchsorted(p, ev, side="right")) - 1
    return float(t[c] + (ev - p[c]) / (p[c + 1] - p[c]) * (t[c + 1] - t[c]))


def linear_slope(values: Sequence[float | None], x: Sequence[float] | None = None) -> float | None:
    """Least-squares slope of ``values`` against ``x`` (default 0, 1, 2, ...).

    ``None`` entries are skipped.  Returns ``None`` when fewer than two
    points remain.
    """
    xs = list(range(len(values))) if x is None else list(x)
    if len(xs) != len(values):
        raise InputError("linear_slope: x and values must have the same length")
    pairs = [(float(a), float(b)) for a, b in zip(xs, values) if b is not None]
    if len(pairs) < 2:
        return None
    xa = np.array([a for a, _ in pairs])
    ya = np.array([b for _, b in pairs])
    xm = xa - xa.mean()
    denom = float(np.sum(xm * xm))
    if denom == 0.0:
        return None
    return float(np.sum(xm * (ya - ya.mean())) / denom)


def period_to_date(start: date, unit: str, t: float) -> date:
    """Convert a position ``t`` on the period axis to a calendar date.

    ``t = 0`` is ``start``; ``t = 1`` is one ``unit`` later.  Months are
    added on the calendar; a fractional month is converted with the number of
    days of the month in which it falls.
    """
    if unit not in PERIOD_UNITS:
        raise InputError(f"period_unit must be one of {PERIOD_UNITS}, got {unit!r}")
    if unit == "day":
        return start + timedelta(days=round(t))
    if unit == "week":
        return start + timedelta(days=round(t * 7))
    whole = math.floor(t)
    frac = t - whole
    month_index = start.year * 12 + (start.month - 1) + whole
    year, month = divmod(month_index, 12)
    month += 1
    days_in_month = calendar.monthrange(year, month)[1]
    base = date(year, month, min(start.day, days_in_month))
    return base + timedelta(days=round(frac * days_in_month))
