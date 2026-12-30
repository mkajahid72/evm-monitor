"""Reading and validating the status CSV and the baseline (JSON or CSV)."""

from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from .models import (
    PERIOD_UNITS,
    Baseline,
    InputError,
    StatusRecord,
    Thresholds,
    WorkPackageBaseline,
)

STATUS_COLUMNS = ("project", "work_package", "period", "planned_value", "earned_value", "actual_cost")
BASELINE_COLUMNS = ("project", "work_package", "bac", "planned_duration")

__all__ = ["InputError", "load_status_csv", "load_baseline", "parse_baseline", "parse_status_rows"]


def _number(value: Any, what: str, where: str) -> float:
    """Parse a finite float or raise a helpful :class:`InputError`."""
    if isinstance(value, bool) or value is None:
        raise InputError(f"{where}: {what} must be a number, got {value!r}")
    try:
        number = float(str(value).replace(",", "").strip()) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        raise InputError(f"{where}: {what} must be a number, got {value!r}") from None
    if not math.isfinite(number):
        raise InputError(f"{where}: {what} must be finite, got {value!r}")
    return number


def _integer(value: Any, what: str, where: str) -> int:
    """Parse a whole number (``3`` and ``3.0`` are accepted, ``3.5`` is not)."""
    number = _number(value, what, where)
    if number != int(number):
        raise InputError(f"{where}: {what} must be a whole number of periods, got {value!r}")
    return int(number)


def _read_csv(path: Path, required: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    """Read a CSV file into ``(line_number, row)`` pairs with normalised headers.

    Blank lines and lines whose first cell starts with ``#`` are ignored.
    """
    if not path.is_file():
        raise InputError(f"file not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header: list[str] | None = None
        header_line = 0
        for header_line, raw in enumerate(reader, start=1):
            if raw and any(cell.strip() for cell in raw) and not raw[0].lstrip().startswith("#"):
                header = raw
                break
        if header is None:
            raise InputError(f"{path}: file is empty")
        names = [h.strip().lower() for h in header]
        missing = [c for c in required if c not in names]
        if missing:
            raise InputError(
                f"{path}: missing required column(s): {', '.join(missing)}. "
                f"Found columns: {', '.join(names) or '(none)'}"
            )
        rows: list[tuple[int, dict[str, str]]] = []
        for line_no, raw in enumerate(reader, start=header_line + 1):
            if not raw or all(not cell.strip() for cell in raw):
                continue
            if raw[0].lstrip().startswith("#"):
                continue
            if len(raw) < len(names):
                raise InputError(f"{path}:{line_no}: expected {len(names)} columns, found {len(raw)}")
            rows.append((line_no, {n: raw[i].strip() for i, n in enumerate(names)}))
    return rows


def parse_status_rows(rows: list[tuple[int, dict[str, Any]]], source: str = "status") -> list[StatusRecord]:
    """Validate raw status rows and convert them into :class:`StatusRecord` objects."""
    records: list[StatusRecord] = []
    seen: dict[tuple[str, str, int], int] = {}
    for line_no, row in rows:
        where = f"{source}:{line_no}"
        project = str(row.get("project", "")).strip()
        wp = str(row.get("work_package", "")).strip()
        if not project or not wp:
            raise InputError(f"{where}: project and work_package must not be empty")
        period = _integer(row.get("period"), "period", where)
        if period < 1:
            raise InputError(f"{where}: period must be >= 1 (period 1 is the first reporting period)")
        pv = _number(row.get("planned_value"), "planned_value", where)
        ev = _number(row.get("earned_value"), "earned_value", where)
        ac = _number(row.get("actual_cost"), "actual_cost", where)
        for name, value in (("planned_value", pv), ("earned_value", ev), ("actual_cost", ac)):
            if value < 0:
                raise InputError(f"{where}: {name} must be >= 0 (cumulative to date), got {value}")
        key = (project, wp, period)
        if key in seen:
            raise InputError(
                f"{where}: duplicate record for project '{project}', work package '{wp}', "
                f"period {period} (first seen on line {seen[key]})"
            )
        seen[key] = line_no
        records.append(StatusRecord(project, wp, period, pv, ev, ac))
    if not records:
        raise InputError(f"{source}: no status records found")
    last: dict[tuple[str, str], StatusRecord] = {}
    for rec in sorted(records, key=lambda r: (r.project, r.work_package, r.period)):
        prev = last.get((rec.project, rec.work_package))
        if prev is not None and rec.planned_value < prev.planned_value:
            raise InputError(
                f"{source}: planned_value must be cumulative (non-decreasing) but falls from "
                f"{prev.planned_value:g} in period {prev.period} to {rec.planned_value:g} in period "
                f"{rec.period} for '{rec.project}' / '{rec.work_package}'"
            )
        last[(rec.project, rec.work_package)] = rec
    return records


def load_status_csv(path: str | Path) -> list[StatusRecord]:
    """Load periodic status records from a CSV file.

    Required columns: ``project, work_package, period, planned_value,
    earned_value, actual_cost``.  Values are cumulative to date; ``period`` is
    a whole number on a time axis shared by the whole portfolio.
    """
    path = Path(path)
    return parse_status_rows(_read_csv(path, STATUS_COLUMNS), source=str(path))


def _parse_work_package(item: dict[str, Any], where: str) -> WorkPackageBaseline:
    project = str(item.get("project", "") or "").strip()
    wp = str(item.get("work_package", "") or "").strip()
    if not project or not wp:
        raise InputError(f"{where}: 'project' and 'work_package' are required")
    where = f"{where} ('{project}' / '{wp}')"
    if item.get("bac") in (None, ""):
        raise InputError(f"{where}: 'bac' (budget at completion) is required")
    if item.get("planned_duration") in (None, ""):
        raise InputError(f"{where}: 'planned_duration' is required")
    bac = _number(item["bac"], "bac", where)
    if bac <= 0:
        raise InputError(f"{where}: bac must be > 0, got {bac:g}")
    duration = _integer(item["planned_duration"], "planned_duration", where)
    if duration <= 0:
        raise InputError(f"{where}: planned_duration must be > 0, got {duration}")
    start_raw = item.get("planned_start")
    start = 0 if start_raw in (None, "") else _integer(start_raw, "planned_start", where)
    if start < 0:
        raise InputError(f"{where}: planned_start must be >= 0, got {start}")
    planned_values: tuple[float, ...] | None = None
    raw_curve = item.get("planned_values")
    if raw_curve not in (None, ""):
        if not isinstance(raw_curve, (list, tuple)) or not raw_curve:
            raise InputError(f"{where}: planned_values must be a non-empty list of cumulative values")
        curve = [_number(v, "planned_values entry", where) for v in raw_curve]
        if any(b < a for a, b in zip(curve, curve[1:])) or curve[0] < 0:
            raise InputError(f"{where}: planned_values must be cumulative (non-negative, non-decreasing)")
        planned_values = tuple(curve)
    return WorkPackageBaseline(project, wp, bac, duration, start, planned_values)


def _parse_date(value: Any, where: str) -> date | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise InputError(f"{where}: start_date must be an ISO date (YYYY-MM-DD), got {value!r}") from None


def _parse_unit(value: Any, where: str) -> str | None:
    if value in (None, ""):
        return None
    unit = str(value).strip().lower()
    if unit not in PERIOD_UNITS:
        raise InputError(f"{where}: period_unit must be one of {', '.join(PERIOD_UNITS)}, got {value!r}")
    return unit


def parse_baseline(data: Any, source: str = "baseline") -> Baseline:
    """Build a :class:`Baseline` from decoded JSON.

    Accepts either an object with a ``work_packages`` list (plus optional
    ``start_date``, ``period_unit`` and ``thresholds``) or a bare list of
    work-package objects.
    """
    if isinstance(data, list):
        data = {"work_packages": data}
    if not isinstance(data, dict):
        raise InputError(f"{source}: expected a JSON object with a 'work_packages' list")
    items = data.get("work_packages")
    if not isinstance(items, list) or not items:
        raise InputError(f"{source}: 'work_packages' must be a non-empty list")
    baseline = Baseline(
        start_date=_parse_date(data.get("start_date"), source),
        period_unit=_parse_unit(data.get("period_unit"), source),
        thresholds=Thresholds.from_dict(data["thresholds"]) if data.get("thresholds") is not None else None,
        note=str(data["_note"]) if data.get("_note") else None,
    )
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise InputError(f"{source}: work_packages[{index}] must be an object")
        wp = _parse_work_package(item, f"{source}: work_packages[{index}]")
        key = (wp.project, wp.work_package)
        if key in baseline.work_packages:
            raise InputError(f"{source}: duplicate baseline entry for '{wp.project}' / '{wp.work_package}'")
        baseline.work_packages[key] = wp
    return baseline


def load_baseline(
    path: str | Path,
    start_date: str | date | None = None,
    period_unit: str | None = None,
) -> Baseline:
    """Load a baseline from JSON (``.json``) or CSV (any other extension).

    CSV columns: ``project, work_package, bac, planned_duration`` and
    optionally ``planned_start``.  ``start_date`` and ``period_unit``, when
    given, override values stored in the file.
    """
    path = Path(path)
    if not path.is_file():
        raise InputError(f"file not found: {path}")
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            raise InputError(f"{path}: invalid JSON ({exc})") from None
        baseline = parse_baseline(data, source=str(path))
    else:
        rows = _read_csv(path, BASELINE_COLUMNS)
        if not rows:
            raise InputError(f"{path}: no baseline rows found")
        baseline = Baseline()
        for line_no, row in rows:
            wp = _parse_work_package(row, f"{path}:{line_no}")
            key = (wp.project, wp.work_package)
            if key in baseline.work_packages:
                raise InputError(f"{path}:{line_no}: duplicate baseline entry for '{wp.project}' / '{wp.work_package}'")
            baseline.work_packages[key] = wp
    if start_date is not None:
        baseline.start_date = start_date if isinstance(start_date, date) else _parse_date(start_date, "--start-date")
    if period_unit is not None:
        baseline.period_unit = _parse_unit(period_unit, "--period-unit")
    return baseline
