"""evmmonitor: earned-value performance monitoring and early warning.

The package computes earned value management (EVM) and earned schedule (ES)
indicators for work packages, projects and a whole portfolio, derives a
red/amber/green early-warning status from configurable thresholds and renders
the result as a text dashboard, JSON or a self-contained HTML report.
"""

from .analysis import Alert, Evaluation, Report, analyse, evaluate_series
from .core import earned_schedule, linear_slope
from .loader import InputError, load_baseline, load_status_csv
from .models import Baseline, StatusRecord, Thresholds, WorkPackageBaseline

__version__ = "0.1.0"

__all__ = [
    "Alert",
    "Baseline",
    "Evaluation",
    "InputError",
    "Report",
    "StatusRecord",
    "Thresholds",
    "WorkPackageBaseline",
    "analyse",
    "earned_schedule",
    "evaluate_series",
    "linear_slope",
    "load_baseline",
    "load_status_csv",
    "__version__",
]
