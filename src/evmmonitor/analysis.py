"""Earned-value analysis for work packages, projects and the portfolio."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Sequence

import numpy as np

from .core import earned_schedule, linear_slope, period_to_date
from .models import Baseline, InputError, StatusRecord, Thresholds, WorkPackageBaseline

GREEN = "GREEN"
AMBER = "AMBER"
RED = "RED"
NOT_STARTED = "NOT_STARTED"
_SEVERITY = {NOT_STARTED: 0, GREEN: 0, AMBER: 1, RED: 2}
_COMPLETE_TOL = 1e-9


@dataclass
class Alert:
    """A plain-language early-warning message with its severity."""

    level: str
    message: str


@dataclass
class Evaluation:
    """All indicators for one work package, project or the portfolio.

    Money values are in the units of the input.  Time values (``es``, ``at``,
    ``ieac_t`` ...) are in periods.  ``planned_start``, ``planned_finish`` and
    ``forecast_finish`` are positions on the common time axis; ``es`` and
    ``at`` are measured from the item's own planned start.
    """

    name: str
    level: str
    project: str | None
    status: str
    complete: bool
    data_date: int
    bac: float
    pv: float
    ev: float
    ac: float
    percent_complete: float | None
    percent_spent: float | None
    cv: float
    sv: float
    cpi: float | None
    spi: float | None
    es: float
    at: float
    sv_t: float | None
    spi_t: float | None
    eac_cpi: float | None
    eac_budget: float
    eac_cpi_spi: float | None
    etc: float | None
    vac: float | None
    tcpi: float | None
    planned_start: int
    planned_duration: int
    planned_finish: int
    ieac_t: float | None
    forecast_finish: float | None
    forecast_delay: float | None
    planned_finish_date: str | None
    forecast_finish_date: str | None
    cpi_trend: float | None
    spi_trend: float | None
    spi_t_trend: float | None
    trend_periods: int
    alerts: list[Alert] = field(default_factory=list)
    history: dict[str, list[Any]] = field(default_factory=dict)
    plan: dict[str, list[Any]] = field(default_factory=dict)
    children: list["Evaluation"] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable nested dictionary."""
        return asdict(self)


@dataclass
class Report:
    """Result of :func:`analyse`: the portfolio tree plus context."""

    portfolio: Evaluation
    thresholds: Thresholds
    data_date: int
    period_unit: str | None = None
    start_date: str | None = None
    data_date_calendar: str | None = None
    warnings: list[str] = field(default_factory=list)
    note: str | None = None

    @property
    def projects(self) -> list[Evaluation]:
        """Project-level evaluations."""
        return self.portfolio.children

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable dictionary."""
        return {
            "data_date": self.data_date,
            "data_date_calendar": self.data_date_calendar,
            "period_unit": self.period_unit,
            "start_date": self.start_date,
            "note": self.note,
            "thresholds": asdict(self.thresholds),
            "warnings": list(self.warnings),
            "portfolio": self.portfolio.to_dict(),
        }


def _div(a: float, b: float) -> float | None:
    """``a / b`` or ``None`` when the denominator is not positive."""
    return float(a / b) if b > 0 else None


def _trailing_below(values: Sequence[float | None], limit: float) -> int:
    """Number of consecutive values at the end of ``values`` that are below ``limit``."""
    count = 0
    for value in reversed(values):
        if value is None or value >= limit:
            break
        count += 1
    return count


def _index_alerts(
    label: str,
    current: float | None,
    history: Sequence[float | None],
    amber: float,
    red: float,
    consecutive: int,
) -> list[Alert]:
    """Threshold alerts for a performance index (CPI, SPI or SPI(t))."""
    if current is None:
        return []
    if current < red:
        run = _trailing_below(history, red)
        if run >= consecutive:
            return [Alert(RED, f"{label} below {red:.2f} for {run} consecutive periods (now {current:.2f})")]
        return [Alert(RED, f"{label} {current:.2f} is below the red threshold {red:.2f}")]
    if current < amber:
        run = _trailing_below(history, amber)
        if run >= consecutive:
            return [Alert(AMBER, f"{label} below {amber:.2f} for {run} consecutive periods (now {current:.2f})")]
        return [Alert(AMBER, f"{label} {current:.2f} is below the amber threshold {amber:.2f}")]
    return []


def evaluate_series(
    name: str,
    pv: Sequence[float],
    ev: Sequence[float],
    ac: Sequence[float],
    bac: float,
    planned_duration: int,
    data_date: int | None = None,
    planned_start: int = 0,
    thresholds: Thresholds | None = None,
    level: str = "work_package",
    project: str | None = None,
    start_date: date | None = None,
    period_unit: str | None = None,
) -> Evaluation:
    """Compute every indicator for one cumulative PV/EV/AC series.

    All three sequences are indexed by time: element ``t`` is the cumulative
    value at the end of period ``t`` and element 0 is the value at time zero
    (normally 0).  ``pv`` should extend to the planned finish (or beyond) so
    that earned schedule can be interpolated when work is ahead of plan;
    ``ev`` and ``ac`` need to reach ``data_date`` only.

    Formulas (cumulative values at the data date, ``AT`` = actual time
    elapsed since the planned start, ``PD`` = planned duration)::

        CV = EV - AC            SV = EV - PV
        CPI = EV / AC           SPI = EV / PV
        ES  = time at which PV(t) equals EV (linear interpolation)
        SV(t) = ES - AT         SPI(t) = ES / AT
        EAC1 = BAC / CPI
        EAC2 = AC + (BAC - EV)
        EAC3 = AC + (BAC - EV) / (CPI * SPI)
        ETC = EAC1 - AC         VAC = BAC - EAC1
        TCPI = (BAC - EV) / (BAC - AC)
        IEAC(t) = PD / SPI(t)   forecast finish = planned start + IEAC(t)

    Args:
        name: Display name.
        pv, ev, ac: Cumulative series indexed by period (index 0 = time 0).
        bac: Budget at completion.
        planned_duration: Planned duration PD in periods.
        data_date: Period of the status date; defaults to the last index of ``ev``.
        planned_start: Position of the planned start on the time axis.
        thresholds: Early-warning thresholds (defaults are used when omitted).
        level: ``"work_package"``, ``"project"`` or ``"portfolio"``.
        project: Owning project name, for work packages.
        start_date, period_unit: Optional calendar mapping for forecast dates.
    """
    th = thresholds or Thresholds()
    pv_a = np.asarray(pv, dtype=float)
    ev_a = np.asarray(ev, dtype=float)
    ac_a = np.asarray(ac, dtype=float)
    if pv_a.ndim != 1 or ev_a.ndim != 1 or ac_a.ndim != 1:
        raise InputError(f"{name}: pv, ev and ac must be one-dimensional sequences")
    if data_date is None:
        data_date = len(ev_a) - 1
    at_axis = int(data_date)
    if at_axis < 0 or min(len(pv_a), len(ev_a), len(ac_a)) <= at_axis:
        raise InputError(f"{name}: pv, ev and ac must each contain values up to the data date (period {at_axis})")
    if bac <= 0:
        raise InputError(f"{name}: bac must be > 0")
    if planned_duration <= 0:
        raise InputError(f"{name}: planned_duration must be > 0")

    times = np.arange(len(pv_a), dtype=float)
    finish = planned_start + planned_duration
    pv_now, ev_now, ac_now = float(pv_a[at_axis]), float(ev_a[at_axis]), float(ac_a[at_axis])
    done_level = bac * (1.0 - _COMPLETE_TOL)
    complete = ev_now >= done_level
    completion_period = int(np.argmax(ev_a[: at_axis + 1] >= done_level)) if complete else None
    not_started = ev_now == 0 and ac_now == 0 and pv_now == 0

    def schedule_at(t: int) -> tuple[float, float | None]:
        """Earned schedule (relative to planned start) and SPI(t) at period ``t``."""
        elapsed_to = t if completion_period is None else min(t, completion_period)
        es_rel = max(0.0, earned_schedule(float(ev_a[t]), times, pv_a) - planned_start)
        elapsed = elapsed_to - planned_start
        return es_rel, (es_rel / elapsed if elapsed > 0 else None)

    cpi = _div(ev_now, ac_now)
    spi = _div(ev_now, pv_now)
    es, spi_t = schedule_at(at_axis)
    at_rel = float((completion_period if completion_period is not None else at_axis) - planned_start)
    sv_t = es - at_rel if at_rel > 0 else None

    eac_cpi = bac / cpi if cpi else None
    eac_budget = ac_now + (bac - ev_now)
    eac_cpi_spi = ac_now + (bac - ev_now) / (cpi * spi) if cpi and spi else None
    if complete:
        eac_cpi = eac_cpi_spi = ac_now
        eac_budget = ac_now
    etc = eac_cpi - ac_now if eac_cpi is not None else None
    vac = bac - eac_cpi if eac_cpi is not None else None
    tcpi = None
    if not complete and bac - ac_now > 0:
        tcpi = (bac - ev_now) / (bac - ac_now)

    ieac_t = planned_duration / spi_t if spi_t else None
    forecast_finish = planned_start + ieac_t if ieac_t is not None else None
    forecast_delay = forecast_finish - finish if forecast_finish is not None else None

    periods = list(range(1, at_axis + 1))
    cpi_hist = [_div(float(ev_a[t]), float(ac_a[t])) for t in periods]
    spi_hist = [_div(float(ev_a[t]), float(pv_a[t])) for t in periods]
    spi_t_hist = [schedule_at(t)[1] for t in periods]
    n = int(th.trend_periods)
    cpi_trend = linear_slope(cpi_hist[-n:], periods[-n:])
    spi_trend = linear_slope(spi_hist[-n:], periods[-n:])
    spi_t_trend = linear_slope(spi_t_hist[-n:], periods[-n:])

    alerts: list[Alert] = []
    if not not_started:
        k = int(th.consecutive_periods)
        alerts += _index_alerts("CPI", cpi, cpi_hist, th.cpi_amber, th.cpi_red, k)
        if spi_t is not None:
            alerts += _index_alerts("SPI(t)", spi_t, spi_t_hist, th.spi_amber, th.spi_red, k)
        else:
            alerts += _index_alerts("SPI", spi, spi_hist, th.spi_amber, th.spi_red, k)
        if ev_now == 0 and ac_now > 0:
            alerts.append(Alert(RED, "Cost has been incurred but no value has been earned yet"))
        if ev_now == 0 and ac_now == 0 and pv_now > 0:
            alerts.append(Alert(RED, "Work was planned to have started but no progress or cost is reported"))
        if eac_cpi is not None:
            overrun = (eac_cpi - bac) / bac
            if overrun >= th.overrun_amber:
                word = "Cost overrun" if complete else "Forecast cost overrun"
                alerts.append(
                    Alert(
                        RED if overrun >= th.overrun_red else AMBER,
                        f"{word} of {overrun:.1%} of budget (EAC {eac_cpi:,.0f} vs BAC {bac:,.0f})",
                    )
                )
        if not complete:
            if bac - ac_now <= 0:
                alerts.append(
                    Alert(RED, "Actual cost has reached the budget at completion while work remains; BAC is no longer achievable")
                )
            elif tcpi is not None and tcpi > th.tcpi_amber:
                alerts.append(
                    Alert(
                        RED if tcpi > th.tcpi_red else AMBER,
                        f"TCPI {tcpi:.2f}: remaining work must be delivered at {tcpi:.2f} of budgeted "
                        f"cost efficiency to finish within BAC",
                    )
                )
        if forecast_delay is not None:
            delay_share = forecast_delay / planned_duration
            if delay_share >= th.delay_amber:
                word = "Completed" if complete else "Forecast completion"
                alerts.append(
                    Alert(
                        RED if delay_share >= th.delay_red else AMBER,
                        f"{word} {forecast_delay:.1f} periods later than planned "
                        f"({ieac_t:.1f} vs planned duration {planned_duration})",
                    )
                )
        if not complete:
            for label, slope, hist in (("CPI", cpi_trend, cpi_hist), ("SPI(t)", spi_t_trend, spi_t_hist)):
                points = sum(v is not None for v in hist[-n:])
                if slope is not None and points >= 3 and slope <= th.trend_slope and slope < 0:
                    alerts.append(
                        Alert(AMBER, f"{label} trending down: {slope:+.3f} per period over the last {points} periods")
                    )

    if not_started:
        status = NOT_STARTED
    else:
        status = max([GREEN] + [a.level for a in alerts], key=lambda s: _SEVERITY[s])

    planned_finish_date = forecast_finish_date = None
    if start_date is not None and period_unit is not None:
        planned_finish_date = period_to_date(start_date, period_unit, finish).isoformat()
        if forecast_finish is not None and math.isfinite(forecast_finish):
            forecast_finish_date = period_to_date(start_date, period_unit, forecast_finish).isoformat()

    return Evaluation(
        name=name,
        level=level,
        project=project,
        status=status,
        complete=bool(complete),
        data_date=at_axis,
        bac=float(bac),
        pv=pv_now,
        ev=ev_now,
        ac=ac_now,
        percent_complete=ev_now / bac,
        percent_spent=ac_now / bac,
        cv=ev_now - ac_now,
        sv=ev_now - pv_now,
        cpi=cpi,
        spi=spi,
        es=float(es),
        at=at_rel,
        sv_t=sv_t,
        spi_t=spi_t,
        eac_cpi=eac_cpi,
        eac_budget=float(eac_budget),
        eac_cpi_spi=eac_cpi_spi,
        etc=etc,
        vac=vac,
        tcpi=tcpi,
        planned_start=int(planned_start),
        planned_duration=int(planned_duration),
        planned_finish=int(finish),
        ieac_t=ieac_t,
        forecast_finish=forecast_finish,
        forecast_delay=forecast_delay,
        planned_finish_date=planned_finish_date,
        forecast_finish_date=forecast_finish_date,
        cpi_trend=cpi_trend,
        spi_trend=spi_trend,
        spi_t_trend=spi_t_trend,
        trend_periods=n,
        alerts=alerts,
        history={
            "period": [0] + periods,
            "pv": [float(x) for x in pv_a[: at_axis + 1]],
            "ev": [float(x) for x in ev_a[: at_axis + 1]],
            "ac": [float(x) for x in ac_a[: at_axis + 1]],
            "cpi": [None] + cpi_hist,
            "spi": [None] + spi_hist,
            "spi_t": [None] + spi_t_hist,
        },
        plan={"period": [int(t) for t in times], "pv": [float(x) for x in pv_a]},
    )


def _work_package_grids(
    wp: WorkPackageBaseline,
    records: list[StatusRecord],
    horizon: int,
    data_date: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build PV (0..horizon) and forward-filled EV/AC (0..data_date) grids for one work package.

    * Reported periods use the reported cumulative values.
    * Gaps between reported periods, and periods after the last report, carry
      the last reported EV and AC forward.
    * After the last reported period the PV curve follows ``planned_values``
      when the baseline supplies them, otherwise a straight line from the
      last known PV to BAC at the planned finish.
    """
    reported = {r.period: r for r in records}
    last = max(reported) if reported else 0
    pv = np.zeros(horizon + 1)
    ev = np.zeros(data_date + 1)
    ac = np.zeros(data_date + 1)
    anchor = max(last, wp.planned_start)
    for t in range(1, horizon + 1):
        if t in reported:
            pv[t] = reported[t].planned_value
        elif t < last or t <= wp.planned_start:
            pv[t] = pv[t - 1]
        elif wp.planned_values is not None:
            pv[t] = max(pv[t - 1], wp.planned_values[min(t, len(wp.planned_values)) - 1])
        elif t >= wp.planned_finish:
            pv[t] = max(wp.bac, pv[t - 1])
        else:
            pv_anchor = pv[anchor]
            pv[t] = pv_anchor + (wp.bac - pv_anchor) * (t - anchor) / (wp.planned_finish - anchor)
            pv[t] = max(pv[t], pv[t - 1])
    for t in range(1, data_date + 1):
        if t in reported:
            ev[t], ac[t] = reported[t].earned_value, reported[t].actual_cost
        else:
            ev[t], ac[t] = ev[t - 1], ac[t - 1]
    return pv, ev, ac


def analyse(
    records: Sequence[StatusRecord],
    baseline: Baseline,
    thresholds: Thresholds | None = None,
    portfolio_name: str = "Portfolio",
) -> Report:
    """Analyse a portfolio.

    Work packages are evaluated at their project's data date (the latest
    period reported for that project); the portfolio is evaluated at the
    latest period reported anywhere.  Project and portfolio indicators are
    computed from the summed PV, EV and AC curves, with BAC summed and the
    planned start/finish taken as the earliest start and latest finish.

    Args:
        records: Status records (see :func:`evmmonitor.loader.load_status_csv`).
        baseline: Baseline with one entry per work package.
        thresholds: Overrides ``baseline.thresholds`` and the defaults.
        portfolio_name: Display name of the top-level node.

    Returns:
        A :class:`Report` whose ``portfolio`` node contains projects, which in
        turn contain work packages.
    """
    if not records:
        raise InputError("no status records to analyse")
    if not baseline.work_packages:
        raise InputError("baseline contains no work packages")
    th = thresholds or baseline.thresholds or Thresholds()
    warnings: list[str] = []

    by_wp: dict[tuple[str, str], list[StatusRecord]] = {}
    for rec in records:
        key = (rec.project, rec.work_package)
        if key not in baseline.work_packages:
            known = ", ".join(f"'{p}' / '{w}'" for p, w in sorted(baseline.work_packages))
            raise InputError(
                f"status record for '{rec.project}' / '{rec.work_package}' has no baseline entry. "
                f"Baseline work packages: {known}"
            )
        by_wp.setdefault(key, []).append(rec)

    global_date = max(r.period for r in records)
    horizon = max(global_date, max(wp.planned_finish for wp in baseline.work_packages.values()))
    project_names = list(dict.fromkeys(p for p, _ in baseline.work_packages))
    project_dates = {p: max((r.period for r in records if r.project == p), default=0) for p in project_names}
    calendar_args = {"start_date": baseline.start_date, "period_unit": baseline.period_unit}

    project_nodes: list[Evaluation] = []
    total_pv = np.zeros(horizon + 1)
    total_ev = np.zeros(global_date + 1)
    total_ac = np.zeros(global_date + 1)
    for project in project_names:
        wps = [wp for (p, _), wp in baseline.work_packages.items() if p == project]
        p_date = project_dates[project]
        if p_date == 0:
            warnings.append(f"Project '{project}' has no status records; it is treated as not started.")
        elif p_date < global_date:
            warnings.append(
                f"Project '{project}' was last reported in period {p_date}; the portfolio is evaluated at "
                f"period {global_date} with that project's EV and AC carried forward."
            )
        p_pv = np.zeros(horizon + 1)
        p_ev = np.zeros(global_date + 1)
        p_ac = np.zeros(global_date + 1)
        children: list[Evaluation] = []
        for wp in wps:
            recs = by_wp.get((wp.project, wp.work_package), [])
            pv, ev, ac = _work_package_grids(wp, recs, horizon, global_date)
            if recs:
                last = max(recs, key=lambda r: r.period)
                if last.period < p_date and last.earned_value < wp.bac * (1 - _COMPLETE_TOL):
                    warnings.append(
                        f"'{project}' / '{wp.work_package}' was last reported in period {last.period}; "
                        f"EV and AC are carried forward to period {p_date}."
                    )
                if max(r.earned_value for r in recs) > wp.bac * (1 + 1e-6):
                    warnings.append(f"'{project}' / '{wp.work_package}': earned value exceeds BAC; check the baseline.")
                if max(r.planned_value for r in recs) > wp.bac * (1 + 1e-6):
                    warnings.append(f"'{project}' / '{wp.work_package}': planned value exceeds BAC; check the baseline.")
            p_pv += pv
            p_ev += ev
            p_ac += ac
            children.append(
                evaluate_series(
                    wp.work_package, pv, ev, ac, wp.bac, wp.planned_duration,
                    data_date=p_date, planned_start=wp.planned_start, thresholds=th,
                    level="work_package", project=project, **calendar_args,
                )
            )
        start = min(wp.planned_start for wp in wps)
        finish = max(wp.planned_finish for wp in wps)
        node = evaluate_series(
            project, p_pv, p_ev, p_ac, sum(wp.bac for wp in wps), finish - start,
            data_date=p_date, planned_start=start, thresholds=th, level="project", **calendar_args,
        )
        node.children = children
        _escalate(node, "work package")
        project_nodes.append(node)
        total_pv += p_pv
        total_ev += p_ev
        total_ac += p_ac

    all_wps = list(baseline.work_packages.values())
    start = min(wp.planned_start for wp in all_wps)
    finish = max(wp.planned_finish for wp in all_wps)
    portfolio = evaluate_series(
        portfolio_name, total_pv, total_ev, total_ac, sum(wp.bac for wp in all_wps), finish - start,
        data_date=global_date, planned_start=start, thresholds=th, level="portfolio", **calendar_args,
    )
    portfolio.children = project_nodes
    _escalate(portfolio, "project")

    data_date_calendar = None
    if baseline.start_date is not None and baseline.period_unit is not None:
        data_date_calendar = period_to_date(baseline.start_date, baseline.period_unit, global_date).isoformat()
    return Report(
        portfolio=portfolio,
        thresholds=th,
        data_date=global_date,
        period_unit=baseline.period_unit,
        start_date=baseline.start_date.isoformat() if baseline.start_date else None,
        data_date_calendar=data_date_calendar,
        warnings=warnings,
        note=baseline.note,
    )


def _escalate(node: Evaluation, child_word: str) -> None:
    """Raise a parent to at least amber when any child is red, and say why."""
    red = [c.name for c in node.children if c.status == RED]
    if not red:
        return
    node.alerts.append(
        Alert(AMBER, f"{len(red)} of {len(node.children)} {child_word}s at RED: {', '.join(red)}")
    )
    if _SEVERITY[node.status] < _SEVERITY[AMBER]:
        node.status = AMBER
