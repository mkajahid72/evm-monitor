"""Tests of the EVM indicators, aggregation and early-warning rules."""

from datetime import date

import pytest

from evmmonitor import (
    Baseline,
    InputError,
    StatusRecord,
    Thresholds,
    WorkPackageBaseline,
    analyse,
    evaluate_series,
)


def hand_example(**kwargs):
    """BAC 400 over 4 periods, linear plan; after 3 periods EV = 240 and AC = 300."""
    return evaluate_series(
        "WP", pv=[0, 100, 200, 300, 400], ev=[0, 80, 160, 240], ac=[0, 100, 200, 300],
        bac=400, planned_duration=4, **kwargs,
    )


def test_basic_indices_match_hand_calculation():
    r = hand_example()
    assert (r.pv, r.ev, r.ac) == (300, 240, 300)
    assert r.cv == pytest.approx(-60)
    assert r.sv == pytest.approx(-60)
    assert r.cpi == pytest.approx(0.8)
    assert r.spi == pytest.approx(0.8)
    assert r.percent_complete == pytest.approx(0.6)


def test_earned_schedule_indicators_match_hand_calculation():
    r = hand_example()
    assert r.es == pytest.approx(2.4)       # 2 + (240 - 200) / (300 - 200)
    assert r.at == pytest.approx(3.0)
    assert r.sv_t == pytest.approx(-0.6)
    assert r.spi_t == pytest.approx(0.8)
    assert r.ieac_t == pytest.approx(5.0)   # PD / SPI(t) = 4 / 0.8
    assert r.forecast_finish == pytest.approx(5.0)
    assert r.forecast_delay == pytest.approx(1.0)


def test_forecasts_match_hand_calculation():
    r = hand_example()
    assert r.eac_cpi == pytest.approx(500.0)              # 400 / 0.8
    assert r.eac_budget == pytest.approx(460.0)           # 300 + (400 - 240)
    assert r.eac_cpi_spi == pytest.approx(550.0)          # 300 + 160 / (0.8 * 0.8)
    assert r.etc == pytest.approx(200.0)                  # 500 - 300
    assert r.vac == pytest.approx(-100.0)                 # 400 - 500
    assert r.tcpi == pytest.approx(1.6)                   # 160 / 100


def test_forecast_dates_use_calendar():
    r = hand_example(start_date=date(2026, 1, 1), period_unit="month")
    assert r.planned_finish_date == "2026-05-01"
    assert r.forecast_finish_date == "2026-06-01"


def test_consecutive_period_alert_and_red_status():
    r = hand_example()
    messages = [a.message for a in r.alerts]
    assert r.status == "RED"
    assert any(m.startswith("CPI below 0.90 for 3 consecutive periods") for m in messages)
    assert any(m.startswith("SPI(t) below 0.90 for 3 consecutive periods") for m in messages)
    assert any("Forecast cost overrun of 25.0%" in m for m in messages)


def test_on_plan_series_is_green_with_no_alerts():
    r = evaluate_series("WP", [0, 100, 200, 300, 400], [0, 100, 200, 300], [0, 100, 200, 300], 400, 4)
    assert r.status == "GREEN"
    assert r.alerts == []
    assert r.cpi == pytest.approx(1.0) and r.spi_t == pytest.approx(1.0)
    assert r.eac_cpi == pytest.approx(400.0) and r.tcpi == pytest.approx(1.0)
    assert r.forecast_delay == pytest.approx(0.0)


def test_thresholds_are_configurable():
    # CPI = SPI(t) = 0.8 is acceptable under very lenient thresholds.
    lenient = Thresholds(
        cpi_amber=0.7, cpi_red=0.6, spi_amber=0.7, spi_red=0.6, tcpi_amber=2.0, tcpi_red=3.0,
        overrun_amber=0.5, overrun_red=0.6, delay_amber=0.5, delay_red=0.6,
    )
    assert hand_example(thresholds=lenient).status == "GREEN"
    with pytest.raises(InputError):
        Thresholds(cpi_amber=0.8, cpi_red=0.9)
    with pytest.raises(InputError):
        Thresholds.from_dict({"cpi_ambre": 0.9})


def test_declining_trend_raises_amber_alert():
    # CPI falls 1.00, 0.98, 0.96, 0.94 -> slope -0.02 per period, CPI still above red.
    ev = [0, 100, 196, 288, 376]
    r = evaluate_series("WP", [0, 100, 200, 300, 400, 500], ev, [0, 100, 200, 300, 400], 500, 5)
    assert r.cpi_trend == pytest.approx(-0.02)
    assert any(a.message.startswith("CPI trending down") for a in r.alerts)


def test_ahead_of_schedule_uses_future_planned_values():
    # EV = 250 after 2 periods; PV reaches 250 halfway through period 3 -> ES = 2.5.
    r = evaluate_series("WP", [0, 100, 200, 300, 400], [0, 120, 250], [0, 120, 250], 400, 4)
    assert r.es == pytest.approx(2.5)
    assert r.spi_t == pytest.approx(1.25)
    assert r.ieac_t == pytest.approx(3.2)


def test_completed_item_keeps_actual_duration():
    # Finishes in period 5 against a 4-period plan and keeps reporting afterwards.
    r = evaluate_series(
        "WP", [0, 100, 200, 300, 400, 400, 400], [0, 80, 160, 240, 320, 400, 400],
        [0, 90, 180, 270, 360, 450, 450], 400, 4,
    )
    assert r.complete is True
    assert r.at == pytest.approx(5.0)
    assert r.spi_t == pytest.approx(0.8)
    assert r.ieac_t == pytest.approx(5.0)
    assert r.eac_cpi == pytest.approx(450.0) and r.vac == pytest.approx(-50.0)
    assert r.tcpi is None


def _portfolio():
    baseline = Baseline()
    for wp in (
        WorkPackageBaseline("P1", "A", bac=400, planned_duration=4),
        WorkPackageBaseline("P1", "B", bac=600, planned_duration=3, planned_start=2),
        WorkPackageBaseline("P2", "C", bac=1000, planned_duration=5),
    ):
        baseline.work_packages[(wp.project, wp.work_package)] = wp
    rows = [
        ("P1", "A", 1, 100, 80, 100), ("P1", "A", 2, 200, 160, 200), ("P1", "A", 3, 300, 240, 300),
        ("P1", "B", 3, 200, 200, 180),
        ("P2", "C", 1, 200, 200, 200), ("P2", "C", 2, 400, 400, 400), ("P2", "C", 3, 600, 600, 600),
    ]
    return [StatusRecord(*r) for r in rows], baseline


def test_project_and_portfolio_roll_up_by_summation():
    records, baseline = _portfolio()
    report = analyse(records, baseline)
    p1, p2 = report.projects
    assert [c.name for c in p1.children] == ["A", "B"]
    assert (p1.bac, p1.pv, p1.ev, p1.ac) == (1000, 500, 440, 480)
    assert p1.cpi == pytest.approx(440 / 480)
    assert p1.spi == pytest.approx(0.88)
    assert (p1.planned_start, p1.planned_duration) == (0, 5)
    pf = report.portfolio
    assert (pf.bac, pf.pv, pf.ev, pf.ac) == (2000, 1100, 1040, 1080)
    assert pf.eac_budget == pytest.approx(1080 + (2000 - 1040))
    assert p2.status == "GREEN"


def test_work_package_with_later_start_measures_time_from_its_own_start():
    records, baseline = _portfolio()
    wp_b = analyse(records, baseline).projects[0].children[1]
    # B starts at t = 2; after one period it has earned its planned 200 -> ES = AT = 1.
    assert wp_b.at == pytest.approx(1.0)
    assert wp_b.es == pytest.approx(1.0)
    assert wp_b.spi_t == pytest.approx(1.0)
    assert wp_b.forecast_finish == pytest.approx(5.0)


def test_project_is_escalated_when_a_work_package_is_red():
    records, baseline = _portfolio()
    p1 = analyse(records, baseline).projects[0]
    assert p1.children[0].status == "RED"
    assert p1.status in ("AMBER", "RED")
    assert any("work packages at RED: A" in a.message for a in p1.alerts)


def test_status_without_baseline_entry_is_rejected():
    records, baseline = _portfolio()
    records.append(StatusRecord("P2", "Unknown", 1, 1, 1, 1))
    with pytest.raises(InputError, match="no baseline entry"):
        analyse(records, baseline)
