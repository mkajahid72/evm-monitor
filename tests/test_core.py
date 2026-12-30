"""Hand-checkable tests of the numerical building blocks."""

from datetime import date

import pytest

from evmmonitor import InputError, earned_schedule, linear_slope
from evmmonitor.core import period_to_date

TIMES = [0, 1, 2, 3, 4]
PV = [0, 100, 200, 300, 400]


def test_earned_schedule_interpolates_between_periods():
    # EV = 240 lies between PV(2) = 200 and PV(3) = 300 -> ES = 2 + 40/100.
    assert earned_schedule(240, TIMES, PV) == pytest.approx(2.4)


def test_earned_schedule_on_non_linear_curve():
    # PV = 0, 10, 40, 90, 100. EV = 65 -> between t=2 (40) and t=3 (90): 2 + 25/50.
    assert earned_schedule(65, TIMES, [0, 10, 40, 90, 100]) == pytest.approx(2.5)


def test_earned_schedule_exactly_on_a_period_and_at_zero():
    assert earned_schedule(200, TIMES, PV) == pytest.approx(2.0)
    assert earned_schedule(0, TIMES, PV) == pytest.approx(0.0)


def test_earned_schedule_is_capped_at_planned_finish():
    # The curve reaches its final value at t = 4 and stays flat afterwards.
    assert earned_schedule(400, [0, 1, 2, 3, 4, 5, 6], PV + [400, 400]) == pytest.approx(4.0)
    assert earned_schedule(450, TIMES, PV) == pytest.approx(4.0)


def test_earned_schedule_rejects_bad_curves():
    with pytest.raises(InputError):
        earned_schedule(10, [0, 1, 2], [0, 50, 40])
    with pytest.raises(InputError):
        earned_schedule(10, [0, 1, 1], [0, 50, 60])


def test_linear_slope_by_hand():
    assert linear_slope([1.0, 0.9, 0.8, 0.7]) == pytest.approx(-0.1)
    # Least squares through (0,1), (1,3), (2,2): slope = 0.5.
    assert linear_slope([1, 3, 2]) == pytest.approx(0.5)
    assert linear_slope([None, 1.0, None, 2.0]) == pytest.approx(0.5)
    assert linear_slope([1.0]) is None
    assert linear_slope([None, None]) is None


def test_period_to_date_units():
    start = date(2026, 1, 1)
    assert period_to_date(start, "month", 12) == date(2027, 1, 1)
    assert period_to_date(start, "month", 1.5) == date(2026, 2, 15)  # half of February (28 days)
    assert period_to_date(start, "week", 2) == date(2026, 1, 15)
    assert period_to_date(start, "day", 10) == date(2026, 1, 11)
    assert period_to_date(date(2026, 1, 31), "month", 1) == date(2026, 2, 28)
