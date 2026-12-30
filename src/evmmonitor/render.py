"""Text dashboard and JSON rendering."""

from __future__ import annotations

import json
from typing import Sequence

from .analysis import Evaluation, Report

_STATUS_LABEL = {"GREEN": "GREEN", "AMBER": "AMBER", "RED": "RED", "NOT_STARTED": "NOT STARTED"}


def fmt_money(value: float | None) -> str:
    """Format a money amount with thousands separators, or ``-`` for missing."""
    return "-" if value is None else f"{value:,.0f}"


def fmt_index(value: float | None, digits: int = 2) -> str:
    """Format an index or period count, or ``-`` for missing."""
    return "-" if value is None else f"{value:.{digits}f}"


def fmt_pct(value: float | None) -> str:
    """Format a fraction as a percentage, or ``-`` for missing."""
    return "-" if value is None else f"{value:.0%}"


def status_label(node: Evaluation) -> str:
    """Human-readable status, flagging completed items."""
    label = _STATUS_LABEL.get(node.status, node.status)
    return f"{label} (done)" if node.complete else label


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]], left: int = 1) -> list[str]:
    """Render a fixed-width table; the first ``left`` columns are left-aligned."""
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h)) for i, h in enumerate(headers)]

    def line(cells: Sequence[str]) -> str:
        parts = [str(c).ljust(widths[i]) if i < left else str(c).rjust(widths[i]) for i, c in enumerate(cells)]
        return "  ".join(parts).rstrip()

    return [line(headers), "  ".join("-" * w for w in widths)] + [line(r) for r in rows]


def _finish(node: Evaluation) -> str:
    """Forecast finish as a date when a calendar is known, otherwise as a period."""
    if node.forecast_finish is None:
        return "-"
    if node.forecast_finish_date:
        return node.forecast_finish_date
    return f"P{node.forecast_finish:.1f}"


def _row(node: Evaluation, indent: str = "") -> list[str]:
    return [
        indent + node.name,
        status_label(node),
        fmt_money(node.bac),
        fmt_pct(node.percent_complete),
        fmt_index(node.cpi),
        fmt_index(node.spi),
        fmt_index(node.spi_t),
        fmt_money(node.eac_cpi),
        fmt_money(node.vac),
        fmt_index(node.tcpi),
        _finish(node),
        "-" if node.forecast_delay is None else f"{node.forecast_delay:+.1f}",
    ]


def render_text(report: Report) -> str:
    """Render the report as a plain-text dashboard."""
    pf = report.portfolio
    unit = report.period_unit or "period"
    out: list[str] = []
    title = f"EARNED VALUE DASHBOARD - {pf.name}"
    out += [title, "=" * len(title)]
    when = f"Data date: period {report.data_date}"
    if report.data_date_calendar:
        when += f" ({report.data_date_calendar}; periods are {unit}s from {report.start_date})"
    out.append(when)
    if report.note:
        out.append(f"Note: {report.note}")
    out.append("")
    out.append(f"Portfolio status: {status_label(pf)}")
    out.append(
        f"  BAC {fmt_money(pf.bac)} | PV {fmt_money(pf.pv)} | EV {fmt_money(pf.ev)} | AC {fmt_money(pf.ac)}"
    )
    out.append(
        f"  CV {fmt_money(pf.cv)} | SV {fmt_money(pf.sv)} | CPI {fmt_index(pf.cpi)} | SPI {fmt_index(pf.spi)}"
        f" | SPI(t) {fmt_index(pf.spi_t)} | TCPI {fmt_index(pf.tcpi)}"
    )
    out.append(
        f"  ES {fmt_index(pf.es)} of AT {fmt_index(pf.at)} {unit}s | SV(t) {fmt_index(pf.sv_t)}"
        f" | IEAC(t) {fmt_index(pf.ieac_t)} vs PD {pf.planned_duration} | forecast finish {_finish(pf)}"
    )
    out.append(
        f"  EAC: BAC/CPI {fmt_money(pf.eac_cpi)} | AC+(BAC-EV) {fmt_money(pf.eac_budget)}"
        f" | AC+(BAC-EV)/(CPI*SPI) {fmt_money(pf.eac_cpi_spi)}"
    )
    out.append(f"  ETC {fmt_money(pf.etc)} | VAC {fmt_money(pf.vac)}")
    out.append(
        f"  Trend over last {pf.trend_periods} periods (slope per period): CPI {fmt_index(pf.cpi_trend, 3)}"
        f" | SPI {fmt_index(pf.spi_trend, 3)} | SPI(t) {fmt_index(pf.spi_t_trend, 3)}"
    )
    out.append("")

    headers = ["Item", "Status", "BAC", "%Cmp", "CPI", "SPI", "SPI(t)", "EAC", "VAC", "TCPI", "Fcst finish", "Delay"]
    rows: list[list[str]] = []
    for project in pf.children:
        rows.append(_row(project))
        rows.extend(_row(wp, indent="  ") for wp in project.children)
    out += _table(headers, rows)
    out.append("")
    out.append(f"EAC = BAC/CPI; VAC = BAC - EAC; Delay = forecast finish - planned finish, in {unit}s.")
    out.append("")

    out.append("ALERTS")
    out.append("------")
    any_alert = False
    for node, label in _walk(pf):
        for alert in node.alerts:
            any_alert = True
            out.append(f"[{alert.level:<5}] {label}: {alert.message}")
    if not any_alert:
        out.append("None.")
    if report.warnings:
        out += ["", "DATA WARNINGS", "-------------"]
        out += [f"- {w}" for w in report.warnings]
    return "\n".join(out) + "\n"


def _walk(portfolio: Evaluation) -> list[tuple[Evaluation, str]]:
    """Portfolio, projects and work packages with a display label each."""
    items: list[tuple[Evaluation, str]] = [(portfolio, portfolio.name)]
    for project in portfolio.children:
        items.append((project, project.name))
        items.extend((wp, f"{project.name} / {wp.name}") for wp in project.children)
    return items


def render_json(report: Report, indent: int = 2) -> str:
    """Render the full report (all levels, histories and alerts) as JSON."""
    return json.dumps(report.to_dict(), indent=indent, ensure_ascii=False) + "\n"
