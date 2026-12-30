"""Command-line interface: ``evmmonitor report ...``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .analysis import AMBER, RED, analyse
from .html_report import render_html
from .loader import InputError, load_baseline, load_status_csv
from .models import PERIOD_UNITS, Thresholds
from .render import _walk, render_json, render_text


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="evmmonitor",
        description="Earned-value performance monitoring and early warning for project portfolios.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    report = sub.add_parser("report", help="analyse a status CSV against a baseline and print a dashboard")
    report.add_argument("status", help="CSV of cumulative status records (project, work_package, period, planned_value, earned_value, actual_cost)")
    report.add_argument("--baseline", required=True, help="baseline file (.json, or .csv with project, work_package, bac, planned_duration[, planned_start])")
    report.add_argument("--html", metavar="FILE", help="also write a self-contained HTML report")
    report.add_argument("--json", metavar="FILE", help="also write the full result as JSON")
    report.add_argument("--thresholds", metavar="FILE", help="JSON file with early-warning thresholds (overrides the baseline file)")
    report.add_argument("--trend-periods", type=int, metavar="N", help="number of recent periods used for the CPI/SPI trend")
    report.add_argument("--start-date", metavar="YYYY-MM-DD", help="calendar date of time zero, to report forecast dates")
    report.add_argument("--period-unit", choices=PERIOD_UNITS, help="length of one period, to report forecast dates")
    report.add_argument("--name", default="Portfolio", help="portfolio name shown in the report")
    report.add_argument("--quiet", action="store_true", help="do not print the text dashboard")
    report.add_argument("--fail-on", choices=("amber", "red"), help="exit with status 2 if any item is at this level or worse")
    return parser


def _load_thresholds(args: argparse.Namespace, from_baseline: Thresholds | None) -> Thresholds:
    """Resolve thresholds from --thresholds, the baseline file and --trend-periods."""
    thresholds = from_baseline or Thresholds()
    if args.thresholds:
        path = Path(args.thresholds)
        if not path.is_file():
            raise InputError(f"file not found: {path}")
        try:
            thresholds = Thresholds.from_dict(json.loads(path.read_text(encoding="utf-8-sig")))
        except json.JSONDecodeError as exc:
            raise InputError(f"{path}: invalid JSON ({exc})") from None
    if args.trend_periods is not None:
        values = {**thresholds.__dict__, "trend_periods": args.trend_periods}
        thresholds = Thresholds.from_dict(values)
    return thresholds


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        records = load_status_csv(args.status)
        baseline = load_baseline(args.baseline, start_date=args.start_date, period_unit=args.period_unit)
        thresholds = _load_thresholds(args, baseline.thresholds)
        report = analyse(records, baseline, thresholds=thresholds, portfolio_name=args.name)
        if not args.quiet:
            sys.stdout.write(render_text(report))
        if args.json:
            Path(args.json).write_text(render_json(report), encoding="utf-8")
        if args.html:
            Path(args.html).write_text(render_html(report), encoding="utf-8")
    except InputError as exc:
        print(f"evmmonitor: error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"evmmonitor: error: {exc}", file=sys.stderr)
        return 1
    if args.fail_on:
        bad = {RED} if args.fail_on == "red" else {RED, AMBER}
        if any(node.status in bad for node, _ in _walk(report.portfolio)):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
