"""Plain data containers used across the package."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import date
from typing import Any

PERIOD_UNITS = ("day", "week", "month")


class InputError(ValueError):
    """Raised when an input file or value is missing, malformed or inconsistent."""


@dataclass(frozen=True)
class StatusRecord:
    """One periodic status line for one work package.

    All three money values are *cumulative to date* at the end of ``period``.
    """

    project: str
    work_package: str
    period: int
    planned_value: float
    earned_value: float
    actual_cost: float


@dataclass(frozen=True)
class WorkPackageBaseline:
    """Baseline of one work package.

    Attributes:
        project: Project name.
        work_package: Work package name (unique within the project).
        bac: Budget at completion (> 0).
        planned_duration: Planned duration in whole periods (> 0).
        planned_start: Period index on the common time axis at which the work
            package is planned to start (0 = start of period 1).
        planned_values: Optional full cumulative planned-value curve, one
            value per period of the common time axis starting at period 1.
            Used to extend the PV curve beyond the last reported period.
    """

    project: str
    work_package: str
    bac: float
    planned_duration: int
    planned_start: int = 0
    planned_values: tuple[float, ...] | None = None

    @property
    def planned_finish(self) -> int:
        """Planned finish on the common time axis (``planned_start + planned_duration``)."""
        return self.planned_start + self.planned_duration


@dataclass(frozen=True)
class Thresholds:
    """Early-warning thresholds.

    An index *below* an ``*_amber`` value turns the item amber, below the
    ``*_red`` value turns it red.  Fractions such as ``overrun_red`` are
    relative to BAC (cost) or planned duration (time).
    """

    cpi_amber: float = 0.95
    cpi_red: float = 0.90
    spi_amber: float = 0.95
    spi_red: float = 0.90
    tcpi_amber: float = 1.05
    tcpi_red: float = 1.10
    overrun_amber: float = 0.05
    overrun_red: float = 0.10
    delay_amber: float = 0.05
    delay_red: float = 0.10
    consecutive_periods: int = 3
    trend_periods: int = 4
    trend_slope: float = -0.01

    def __post_init__(self) -> None:
        if not self.cpi_red <= self.cpi_amber:
            raise InputError("thresholds: cpi_red must be <= cpi_amber")
        if not self.spi_red <= self.spi_amber:
            raise InputError("thresholds: spi_red must be <= spi_amber")
        if not self.tcpi_amber <= self.tcpi_red:
            raise InputError("thresholds: tcpi_amber must be <= tcpi_red")
        if not self.overrun_amber <= self.overrun_red:
            raise InputError("thresholds: overrun_amber must be <= overrun_red")
        if not self.delay_amber <= self.delay_red:
            raise InputError("thresholds: delay_amber must be <= delay_red")
        if int(self.consecutive_periods) < 1:
            raise InputError("thresholds: consecutive_periods must be >= 1")
        if int(self.trend_periods) < 2:
            raise InputError("thresholds: trend_periods must be >= 2")
        if self.trend_slope > 0:
            raise InputError("thresholds: trend_slope must be <= 0 (a declining slope)")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Thresholds":
        """Build thresholds from a mapping, rejecting unknown keys."""
        if not isinstance(data, dict):
            raise InputError("thresholds must be a JSON object")
        known = {f.name: f.type for f in fields(cls)}
        unknown = sorted(set(data) - set(known))
        if unknown:
            raise InputError(
                f"unknown threshold key(s): {', '.join(unknown)}; "
                f"valid keys are: {', '.join(known)}"
            )
        clean: dict[str, Any] = {}
        for key, value in data.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise InputError(f"threshold '{key}' must be a number, got {value!r}")
            clean[key] = int(value) if key in ("consecutive_periods", "trend_periods") else float(value)
        return cls(**clean)


@dataclass
class Baseline:
    """Baseline of a portfolio: one entry per (project, work package)."""

    work_packages: dict[tuple[str, str], WorkPackageBaseline] = field(default_factory=dict)
    start_date: date | None = None
    period_unit: str | None = None
    thresholds: Thresholds | None = None
    note: str | None = None
