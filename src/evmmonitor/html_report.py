"""Self-contained static HTML report with inline CSS and inline SVG S-curves."""

from __future__ import annotations

import math
from html import escape
from typing import Sequence

from .analysis import Evaluation, Report
from .render import _finish, _walk, fmt_index, fmt_money, fmt_pct, status_label

_CSS = """
:root{--ink:#1c2430;--muted:#5d6878;--line:#d9dee6;--bg:#f6f7f9;--card:#fff;
--green:#1e8e4e;--amber:#c97a00;--red:#c62f2f;--grey:#7a8494;--pv:#2f62c9;--ev:#1e8e4e;--ac:#c62f2f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:0 0 10px}
.meta{color:var(--muted);margin:0 0 16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:0 0 16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:12px 0 0}
.kpi{border:1px solid var(--line);border-radius:6px;padding:8px 10px}
.kpi b{display:block;font-size:17px}.kpi span{color:var(--muted);font-size:12px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:600}
tr.project td{font-weight:600;background:#fafbfc}
td.wp{padding-left:22px}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;color:#fff;font-size:12px;font-weight:600}
.GREEN{background:var(--green)}.AMBER{background:var(--amber)}.RED{background:var(--red)}.NOT_STARTED{background:var(--grey)}
ul.alerts{list-style:none;margin:0;padding:0}
ul.alerts li{padding:5px 0;border-bottom:1px solid var(--line)}
ul.alerts li:last-child{border-bottom:0}
svg{max-width:100%;height:auto}
svg text{font:11px system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;fill:#5d6878}
.note{color:var(--muted);font-size:12px}
"""


def _nice_step(span: float, target: int = 5) -> float:
    """A 'nice' axis step (1, 2 or 5 times a power of ten) for ``span``."""
    if span <= 0:
        return 1.0
    raw = span / target
    power = 10 ** math.floor(math.log10(raw))
    for mult in (1, 2, 5, 10):
        if raw <= mult * power:
            return mult * power
    return 10 * power


def _short(value: float) -> str:
    """Compact axis label (1.5M, 250k, 80)."""
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(value) >= limit:
            return f"{value / limit:.3g}{suffix}"
    return f"{value:.3g}"


def svg_scurve(node: Evaluation, width: int = 720, height: int = 300) -> str:
    """Return an inline SVG S-curve chart (PV, EV, AC) for ``node``."""
    plan_t: Sequence[float] = node.plan["period"]
    plan_pv: Sequence[float] = node.plan["pv"]
    hist_t: Sequence[float] = node.history["period"]
    ev: Sequence[float] = node.history["ev"]
    ac: Sequence[float] = node.history["ac"]
    left, right, top, bottom = 56, 16, 14, 34
    x_max = max(1.0, float(plan_t[-1]))
    y_top = max(max(plan_pv), max(ev), max(ac), 1.0)
    step = _nice_step(y_top)
    y_max = math.ceil(y_top / step) * step
    pw, ph = width - left - right, height - top - bottom

    def sx(t: float) -> float:
        return left + pw * t / x_max

    def sy(v: float) -> float:
        return top + ph * (1 - v / y_max)

    def path(ts: Sequence[float], vs: Sequence[float]) -> str:
        return " ".join(f"{'M' if i == 0 else 'L'}{sx(t):.1f},{sy(v):.1f}" for i, (t, v) in enumerate(zip(ts, vs)))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="S-curve of planned value, earned value and actual cost for {escape(node.name, quote=True)}">'
    ]
    ticks = int(round(y_max / step))
    for i in range(ticks + 1):
        v = i * step
        y = sy(v)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#e6e9ee"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end">{_short(v)}</text>')
    x_step = max(1, int(_nice_step(x_max, 10)))
    t = 0
    while t <= x_max:
        parts.append(f'<text x="{sx(t):.1f}" y="{height - bottom + 15}" text-anchor="middle">{t}</text>')
        t += x_step
    parts.append(f'<text x="{left + pw / 2:.1f}" y="{height - 4}" text-anchor="middle">Period</text>')
    parts.append(f'<line x1="{left}" y1="{top + ph}" x2="{width - right}" y2="{top + ph}" stroke="#9aa3b0"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + ph}" stroke="#9aa3b0"/>')
    xd = sx(node.data_date)
    parts.append(f'<line x1="{xd:.1f}" y1="{top}" x2="{xd:.1f}" y2="{top + ph}" stroke="#9aa3b0" stroke-dasharray="3 3"/>')
    parts.append(f'<text x="{xd - 4:.1f}" y="{top + 10}" text-anchor="end">data date</text>')
    parts.append(f'<path d="{path(plan_t, plan_pv)}" fill="none" stroke="#2f62c9" stroke-width="2" stroke-dasharray="6 3"/>')
    parts.append(f'<path d="{path(hist_t, ac)}" fill="none" stroke="#c62f2f" stroke-width="2"/>')
    parts.append(f'<path d="{path(hist_t, ev)}" fill="none" stroke="#1e8e4e" stroke-width="2"/>')
    lx = left + 10
    for i, (label, colour, dash) in enumerate(
        (("PV (planned value)", "#2f62c9", ' stroke-dasharray="6 3"'), ("EV (earned value)", "#1e8e4e", ""), ("AC (actual cost)", "#c62f2f", ""))
    ):
        y = top + 26 + i * 15
        parts.append(f'<line x1="{lx}" y1="{y}" x2="{lx + 22}" y2="{y}" stroke="{colour}" stroke-width="2"{dash}/>')
        parts.append(f'<text x="{lx + 28}" y="{y + 4}">{label}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _badge(node: Evaluation) -> str:
    return f'<span class="badge {escape(node.status)}">{escape(status_label(node))}</span>'


def _kpi(label: str, value: str) -> str:
    return f'<div class="kpi"><b>{escape(value)}</b><span>{escape(label)}</span></div>'


def _table_row(node: Evaluation, cls: str) -> str:
    cells = [
        fmt_money(node.bac), fmt_money(node.pv), fmt_money(node.ev), fmt_money(node.ac),
        fmt_pct(node.percent_complete), fmt_index(node.cpi), fmt_index(node.spi), fmt_index(node.spi_t),
        fmt_money(node.eac_cpi), fmt_money(node.eac_budget), fmt_money(node.eac_cpi_spi),
        fmt_money(node.vac), fmt_index(node.tcpi), _finish(node),
        "-" if node.forecast_delay is None else f"{node.forecast_delay:+.1f}",
    ]
    row_cls = ' class="project"' if cls == "project" else ""
    name_cls = ' class="wp"' if cls == "wp" else ""
    return (
        f"<tr{row_cls}><td{name_cls}>{escape(node.name)}</td><td>{_badge(node)}</td>"
        + "".join(f"<td>{escape(c)}</td>" for c in cells)
        + "</tr>"
    )


def render_html(report: Report, title: str = "Earned value performance report") -> str:
    """Render the report as one static HTML document.

    The document has no external dependencies: styling is inline CSS and the
    charts are inline SVG.  All names taken from the input are HTML-escaped.
    """
    pf = report.portfolio
    unit = report.period_unit or "period"
    when = f"Data date: period {report.data_date}"
    if report.data_date_calendar:
        when += f" ({report.data_date_calendar}; periods are {unit}s from {report.start_date})"
    head = [
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(title)}</title>", f"<style>{_CSS}</style>", "</head>", "<body>", "<main>",
        f"<h1>{escape(title)}</h1>", f'<p class="meta">{escape(pf.name)} &middot; {escape(when)}</p>',
    ]
    body: list[str] = []
    if report.note:
        body.append(f'<p class="note">Note: {escape(report.note)}</p>')

    body.append('<section class="card">')
    body.append(f"<h2>Portfolio {_badge(pf)}</h2>")
    body.append('<div class="kpis">')
    for label, value in (
        ("BAC", fmt_money(pf.bac)), ("PV", fmt_money(pf.pv)), ("EV", fmt_money(pf.ev)), ("AC", fmt_money(pf.ac)),
        ("CPI", fmt_index(pf.cpi)), ("SPI", fmt_index(pf.spi)), ("SPI(t)", fmt_index(pf.spi_t)),
        ("TCPI", fmt_index(pf.tcpi)), ("EAC = BAC/CPI", fmt_money(pf.eac_cpi)), ("VAC", fmt_money(pf.vac)),
        ("Forecast finish", _finish(pf)),
        (f"Delay ({unit}s)", "-" if pf.forecast_delay is None else f"{pf.forecast_delay:+.1f}"),
    ):
        body.append(_kpi(label, value))
    body.append("</div>")
    body.append(svg_scurve(pf))
    body.append("</section>")

    body.append('<section class="card"><h2>Projects and work packages</h2><div class="scroll"><table>')
    headers = ["Item", "Status", "BAC", "PV", "EV", "AC", "% complete", "CPI", "SPI", "SPI(t)",
               "EAC BAC/CPI", "EAC AC+(BAC-EV)", "EAC AC+(BAC-EV)/(CPI&middot;SPI)", "VAC", "TCPI",
               "Forecast finish", "Delay"]
    body.append("<thead><tr>" + "".join(f"<th>{h}</th>" for h in headers) + "</tr></thead><tbody>")
    for project in pf.children:
        body.append(_table_row(project, "project"))
        body.extend(_table_row(wp, "wp") for wp in project.children)
    body.append("</tbody></table></div>")
    body.append(f'<p class="note">VAC = BAC &minus; BAC/CPI. Delay = forecast finish &minus; planned finish, in {escape(unit)}s. '
                "Forecast finish = planned start + PD / SPI(t).</p></section>")

    body.append('<section class="card"><h2>Alerts</h2>')
    alerts = [(node, label, a) for node, label in _walk(pf) for a in node.alerts]
    if alerts:
        body.append('<ul class="alerts">')
        for _node, label, alert in alerts:
            body.append(
                f'<li><span class="badge {escape(alert.level)}">{escape(alert.level)}</span> '
                f"<strong>{escape(label)}</strong>: {escape(alert.message)}</li>"
            )
        body.append("</ul>")
    else:
        body.append("<p>No alerts.</p>")
    body.append("</section>")

    for project in pf.children:
        body.append('<section class="card">')
        body.append(f"<h2>{escape(project.name)} {_badge(project)}</h2>")
        body.append(svg_scurve(project))
        body.append(
            f'<p class="note">Trend over the last {project.trend_periods} periods (slope per period): '
            f"CPI {fmt_index(project.cpi_trend, 3)}, SPI {fmt_index(project.spi_trend, 3)}, "
            f"SPI(t) {fmt_index(project.spi_t_trend, 3)}.</p>"
        )
        body.append("</section>")

    if report.warnings:
        body.append('<section class="card"><h2>Data warnings</h2><ul>')
        body.extend(f"<li>{escape(w)}</li>" for w in report.warnings)
        body.append("</ul></section>")

    tail = ["</main>", "</body>", "</html>"]
    return "\n".join(head + body + tail) + "\n"
