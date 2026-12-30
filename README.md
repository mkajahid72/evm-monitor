# evm-monitor

Earned-value performance monitoring and early warning for development project
portfolios: land development, industrial parks, economic zones, infrastructure
packages and similar capital programmes.

`evm-monitor` reads periodic status records (planned value, earned value,
actual cost) and a baseline (budget and planned duration per work package),
computes the standard earned value management (EVM) and earned schedule (ES)
indicators for every work package, project and the whole portfolio, and turns
them into a red/amber/green status with plain-language alerts. Results are
available as a text dashboard, JSON and a self-contained HTML report with
S-curve charts.

## The problem it addresses

Large development programmes are usually reported one project at a time, with
cost and schedule discussed separately and problems recognised only when a
milestone is missed or a budget is exhausted. Earned value analysis ties cost,
schedule and physical progress together, and the indices it produces can
show a deteriorating work package several periods before the overrun or delay
becomes visible in the headline figures. This tool applies the same
calculations consistently across a portfolio and reduces them to a short list
of items that need attention, so that monitoring effort goes where delays and
cost overruns are forming.

It is a calculation and reporting tool. It does not replace a scheduling
system, a cost-control system or professional judgement.

## Install

Requires Python 3.10 or later. The only runtime dependency is `numpy`.

```bash
git clone https://github.com/mkajahid72/evm-monitor.git
cd evm-monitor
pip install -e .
```

Run the tests with `pip install pytest` followed by `python -m pytest -q`.

## Quickstart

The `examples/` folder contains a small **synthetic, illustrative** data set:
two invented projects with eight work packages and ten monthly status
periods. The figures were made up for demonstration and do not describe any
real project.

```bash
evmmonitor report examples/status.csv --baseline examples/baseline.json
```

Output:

```text
EARNED VALUE DASHBOARD - Portfolio
==================================
Data date: period 10 (2026-11-01; periods are months from 2026-01-01)
Note: SYNTHETIC, ILLUSTRATIVE DATA ONLY. Project names, budgets and progress figures are invented for demonstration and do not describe any real project.

Portfolio status: GREEN
  BAC 67,000,000 | PV 32,323,000 | EV 30,975,000 | AC 32,503,000
  CV -1,528,000 | SV -1,348,000 | CPI 0.95 | SPI 0.96 | SPI(t) 0.97 | TCPI 1.04
  ES 9.69 of AT 10.00 months | SV(t) -0.31 | IEAC(t) 24.77 vs PD 24 | forecast finish 2028-01-25
  EAC: BAC/CPI 70,305,117 | AC+(BAC-EV) 68,528,000 | AC+(BAC-EV)/(CPI*SPI) 71,950,226
  ETC 37,802,117 | VAC -3,305,117
  Trend over last 4 periods (slope per period): CPI -0.009 | SPI 0.001 | SPI(t) -0.000

Item                                  Status         BAC  %Cmp   CPI   SPI  SPI(t)         EAC         VAC  TCPI  Fcst finish  Delay
------------------------------  ------------  ----------  ----  ----  ----  ------  ----------  ----------  ----  -----------  -----
Industrial Park A                      AMBER  35,500,000   52%  0.93  0.95    0.96  38,343,214  -2,843,214  1.10   2027-09-25   +0.8
  Site preparation and grading    RED (done)   4,200,000  100%  0.99  1.00    0.86   4,234,000     -34,000     -   2026-08-01   +1.0
  Internal roads and drainage            RED   6,500,000   90%  0.84  0.90    0.81   7,737,723  -1,237,723     -   2026-12-29   +1.9
  Utilities and substation               RED   9,800,000   76%  0.96  0.97    0.97  10,208,168    -408,168  1.15   2027-02-09   +0.3
  Standard factory shells              GREEN  15,000,000    7%  0.97  1.00    1.00  15,459,046    -459,046  1.00   2027-09-01   +0.0
Logistics Zone B                       GREEN  31,500,000   39%  1.00  0.97    0.98  31,606,513    -106,513  1.00   2028-01-17   +0.5
  Land grading and fill         GREEN (done)   3,100,000  100%  1.04  1.00    1.00   2,995,000     105,000     -   2026-06-01   +0.0
  Access road and gate complex         GREEN   5,400,000   98%  1.03  1.02    1.07   5,242,432     157,568  0.36   2026-11-14   -0.6
  Warehouse block 1                    AMBER  12,000,000   33%  0.93  0.89    0.93  12,903,966    -903,966  1.04   2027-06-29   +0.9
  Warehouse block 2              NOT STARTED  11,000,000    0%     -     -       -           -           -  1.00            -      -

EAC = BAC/CPI; VAC = BAC - EAC; Delay = forecast finish - planned finish, in months.

ALERTS
------
[AMBER] Industrial Park A: CPI below 0.95 for 3 consecutive periods (now 0.93)
[AMBER] Industrial Park A: Forecast cost overrun of 8.0% of budget (EAC 38,343,214 vs BAC 35,500,000)
[AMBER] Industrial Park A: TCPI 1.10: remaining work must be delivered at 1.10 of budgeted cost efficiency to finish within BAC
[AMBER] Industrial Park A: 3 of 4 work packages at RED: Site preparation and grading, Internal roads and drainage, Utilities and substation
[RED  ] Industrial Park A / Site preparation and grading: SPI(t) below 0.90 for 4 consecutive periods (now 0.86)
[RED  ] Industrial Park A / Site preparation and grading: Completed 1.0 periods later than planned (7.0 vs planned duration 6)
[RED  ] Industrial Park A / Internal roads and drainage: CPI below 0.90 for 4 consecutive periods (now 0.84)
[RED  ] Industrial Park A / Internal roads and drainage: SPI(t) below 0.90 for 5 consecutive periods (now 0.81)
[RED  ] Industrial Park A / Internal roads and drainage: Forecast cost overrun of 19.0% of budget (EAC 7,737,723 vs BAC 6,500,000)
[RED  ] Industrial Park A / Internal roads and drainage: Actual cost has reached the budget at completion while work remains; BAC is no longer achievable
[RED  ] Industrial Park A / Internal roads and drainage: Forecast completion 1.9 periods later than planned (9.9 vs planned duration 8)
[AMBER] Industrial Park A / Internal roads and drainage: CPI trending down: -0.019 per period over the last 4 periods
[AMBER] Industrial Park A / Internal roads and drainage: SPI(t) trending down: -0.020 per period over the last 4 periods
[RED  ] Industrial Park A / Utilities and substation: TCPI 1.15: remaining work must be delivered at 1.15 of budgeted cost efficiency to finish within BAC
[AMBER] Logistics Zone B / Warehouse block 1: CPI below 0.95 for 3 consecutive periods (now 0.93)
[AMBER] Logistics Zone B / Warehouse block 1: SPI(t) below 0.95 for 5 consecutive periods (now 0.93)
[AMBER] Logistics Zone B / Warehouse block 1: Forecast cost overrun of 7.5% of budget (EAC 12,903,966 vs BAC 12,000,000)
[AMBER] Logistics Zone B / Warehouse block 1: Forecast completion 0.9 periods later than planned (12.9 vs planned duration 12)
```

Add `--html report.html` for the HTML report (a sample generated from the
example data is in `examples/output/report.html`) and `--json out.json` for
the complete result, including the period-by-period history of every
indicator.

### Command-line options

```text
evmmonitor report STATUS --baseline FILE
                  [--html FILE] [--json FILE] [--thresholds FILE]
                  [--trend-periods N] [--start-date YYYY-MM-DD]
                  [--period-unit {day,week,month}] [--name NAME]
                  [--quiet] [--fail-on {amber,red}]
```

| Option | Meaning |
| --- | --- |
| `--baseline FILE` | Baseline, JSON or CSV (required). |
| `--html FILE` | Write a self-contained HTML report (inline CSS and inline SVG, no scripts or external assets). |
| `--json FILE` | Write the full result as JSON. |
| `--thresholds FILE` | JSON object of thresholds; overrides the `thresholds` block of the baseline file. |
| `--trend-periods N` | Number of recent periods used for trend slopes (default 4). |
| `--start-date`, `--period-unit` | Calendar date of time zero and the length of a period, used to express forecast finishes as dates. Override the baseline file. |
| `--name NAME` | Portfolio name shown in the report. |
| `--quiet` | Do not print the text dashboard. |
| `--fail-on {amber,red}` | Exit with status 2 if any item is at that level or worse (useful in scheduled jobs). |

Exit status: `0` success, `1` input error, `2` `--fail-on` condition met.

### Python API

```python
from evmmonitor import analyse, load_baseline, load_status_csv, evaluate_series

report = analyse(load_status_csv("examples/status.csv"),
                 load_baseline("examples/baseline.json"))
for project in report.projects:
    print(project.name, project.status, round(project.cpi, 2))

# A single series, without any files (index 0 is time zero):
r = evaluate_series("WP", pv=[0, 100, 200, 300, 400], ev=[0, 80, 160, 240],
                    ac=[0, 100, 200, 300], bac=400, planned_duration=4)
print(r.cpi, r.es, r.ieac_t)   # 0.8 2.4 5.0
```

## Methods

All inputs are cumulative to date. Notation: `PV` planned value, `EV` earned
value, `AC` actual cost, `BAC` budget at completion, `PD` planned duration,
`AT` actual time elapsed since the planned start, all at the data date.

### Cost and schedule indicators

| Indicator | Formula |
| --- | --- |
| Cost variance | `CV = EV - AC` |
| Schedule variance | `SV = EV - PV` |
| Cost performance index | `CPI = EV / AC` |
| Schedule performance index | `SPI = EV / PV` |
| Percent complete / spent | `EV / BAC`, `AC / BAC` |

### Earned schedule

Earned schedule is the time at which the planned-value curve reaches the
current earned value. With `C` the last period whose planned value does not
exceed `EV`:

```text
ES     = C + (EV - PV_C) / (PV_{C+1} - PV_C)
SV(t)  = ES - AT
SPI(t) = ES / AT
```

Unlike `SPI`, which always drifts back to 1.0 as a late project nears
completion, `SPI(t)` remains a meaningful measure of schedule performance to
the end. The early-warning rules therefore use `SPI(t)` and fall back to `SPI`
only when `SPI(t)` is undefined.

### Forecasts

| Indicator | Formula | Assumption about remaining work |
| --- | --- | --- |
| `EAC` (CPI) | `BAC / CPI` | continues at the cost efficiency achieved so far |
| `EAC` (budget rate) | `AC + (BAC - EV)` | is performed at the budgeted rate |
| `EAC` (CPI and SPI) | `AC + (BAC - EV) / (CPI * SPI)` | is affected by both cost and schedule performance |
| Estimate to complete | `ETC = EAC - AC`, with `EAC = BAC / CPI` | |
| Variance at completion | `VAC = BAC - EAC`, with `EAC = BAC / CPI` | |
| To-complete performance index | `TCPI = (BAC - EV) / (BAC - AC)` | cost efficiency needed on remaining work to finish within `BAC` |
| Forecast duration | `IEAC(t) = PD / SPI(t)` | continues at the schedule efficiency achieved so far |
| Forecast finish | planned start + `IEAC(t)` | |

All three `EAC` values are reported; alerts on forecast overrun use
`BAC / CPI`.

### Trend

For CPI, SPI and SPI(t) the tool fits an ordinary least-squares line through
the cumulative index values of the last `N` periods (default 4) and reports
its slope per period. A slope at or below `trend_slope` (default -0.01) over
at least three periods raises an amber alert.

### Roll-up

Project indicators are computed from the summed PV, EV and AC curves of the
project's work packages, with `BAC` summed, the planned start taken as the
earliest work-package start and the planned finish as the latest. The
portfolio is rolled up from all work packages in the same way. Earned schedule
at project and portfolio level is computed on the summed planned-value curve.

### Early-warning rules

Each item receives the worst level raised by any rule. Default thresholds:

| Rule | Amber | Red |
| --- | --- | --- |
| `CPI` below | 0.95 | 0.90 |
| `SPI(t)` below (`SPI` if `SPI(t)` is undefined) | 0.95 | 0.90 |
| `TCPI` above | 1.05 | 1.10 |
| Forecast cost overrun `(BAC/CPI - BAC) / BAC` at or above | 5% | 10% |
| Forecast delay `(IEAC(t) - PD) / PD` at or above | 5% | 10% |
| Declining CPI or SPI(t) trend | slope <= -0.01 per period | - |
| Actual cost has reached BAC with work remaining | - | always |
| Cost incurred with no earned value, or planned work not started | - | always |
| A child item is red | parent is at least amber | - |

When an index has been below a threshold for `consecutive_periods` (default 3)
or more periods in a row, the alert says so, for example
`CPI below 0.90 for 4 consecutive periods (now 0.84)`.

Thresholds can be set in the baseline JSON (`"thresholds": {...}`) or in a
separate file passed with `--thresholds`. Valid keys: `cpi_amber`, `cpi_red`,
`spi_amber`, `spi_red`, `tcpi_amber`, `tcpi_red`, `overrun_amber`,
`overrun_red`, `delay_amber`, `delay_red`, `consecutive_periods`,
`trend_periods`, `trend_slope`.

## Input reference

### Status file (CSV)

One row per work package per reporting period. Blank lines and lines starting
with `#` are ignored.

| Column | Type | Description |
| --- | --- | --- |
| `project` | text | Project name. |
| `work_package` | text | Work package name, unique within the project. |
| `period` | whole number >= 1 | Reporting period on a time axis shared by the whole portfolio. Period `n` ends at time `n`. |
| `planned_value` | number >= 0 | Cumulative planned value at the end of the period. Must not decrease. |
| `earned_value` | number >= 0 | Cumulative earned value at the end of the period. |
| `actual_cost` | number >= 0 | Cumulative actual cost at the end of the period. |

### Baseline file (JSON)

```json
{
  "_note": "free text, shown in the reports",
  "start_date": "2026-01-01",
  "period_unit": "month",
  "thresholds": {"cpi_amber": 0.95, "cpi_red": 0.90},
  "work_packages": [
    {
      "project": "Industrial Park A",
      "work_package": "Internal roads and drainage",
      "bac": 6500000,
      "planned_start": 2,
      "planned_duration": 8,
      "planned_values": null
    }
  ]
}
```

| Key | Required | Description |
| --- | --- | --- |
| `work_packages[].project`, `.work_package` | yes | Must match the status file exactly. |
| `work_packages[].bac` | yes | Budget at completion, > 0. |
| `work_packages[].planned_duration` | yes | Planned duration in whole periods, > 0. |
| `work_packages[].planned_start` | no (default 0) | Time at which the work package is planned to start: `0` means the start of period 1, `2` the start of period 3. |
| `work_packages[].planned_values` | no | Full cumulative planned-value curve, one value per period of the shared time axis starting at period 1. Used beyond the last reported period. |
| `start_date`, `period_unit` | no | ISO date of time zero and `day`, `week` or `month`. When both are given, forecast finishes are also shown as dates. |
| `thresholds` | no | Early-warning thresholds (see above). |

A baseline can also be a CSV file with columns `project, work_package, bac,
planned_duration` and optionally `planned_start`.

Every work package in the status file must have a baseline entry. Baseline
entries with no status records are reported as not started.

## Limitations and assumptions

- The indicators are only as good as the earned-value measurement behind
  them. The tool does not check how percent complete was assessed.
- Forecasts are simple index-based extrapolations of performance to date.
  They are not a substitute for a bottom-up estimate or a schedule risk
  analysis, and they are unstable early in a work package when little value
  has been earned.
- Earned schedule ignores the critical path: work earned on non-critical
  activities counts the same as work on critical ones.
- Periods are whole numbers on one time axis for the whole portfolio, and
  planned starts and durations are whole periods.
- When work is ahead of plan, earned schedule needs planned values beyond the
  data date. If the baseline does not provide `planned_values`, the planned
  curve is extended as a straight line from the last reported planned value
  to `BAC` at the planned finish.
- If a work package or project has no record for a period, its last reported
  EV and AC are carried forward (and a data warning is shown when this
  affects the result), while its planned value continues along the plan.
- On a flat stretch of the planned-value curve, ES takes the latest time at
  which planned value equals earned value.
- A work package is treated as complete when `EV >= BAC`; its actual duration
  is then fixed at the first period in which that happened. A completed item
  keeps the status its final indices give it.
- Project and portfolio roll-ups add money values without any weighting,
  currency conversion or escalation. All amounts must be in one currency and
  price basis.
- Re-baselining is not modelled: one baseline per work package.
- The default thresholds are conventional starting points, not calibrated
  values. Set them to suit the organisation's own tolerance.
- The example data are synthetic and for illustration only.

## Licence

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 MKA Shahinoor Rahman Jahid.

To cite this software, see [CITATION.cff](CITATION.cff).
