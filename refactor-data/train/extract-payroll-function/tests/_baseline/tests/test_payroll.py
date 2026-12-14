"""Behavioural tests for compute_payslip (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from payroll import compute_payslip  # noqa: E402

WEEK = [{"day": d, "hours": 8} for d in ("mon", "tue", "wed", "thu", "fri")]


def pick(slip, *keys):
    return tuple(slip[k] for k in keys)


def test_standard_week_full_slip():
    slip = compute_payslip({"id": "e1", "rate": 20}, WEEK)
    assert slip == {
        "employee": "e1", "period": "weekly",
        "regular_hours": 40.0, "overtime_hours": 0.0, "gross": 800.0,
        "pension": 0.0, "union_dues": 0.0, "income_tax": 76.0,
        "social": 49.6, "medicare": 11.6, "garnishment": 0.0, "net": 662.8,
    }


def test_long_day_and_weekly_cap_overtime():
    entries = WEEK[:4] + [{"day": "fri", "hours": 11}]
    slip = compute_payslip({"id": "e2", "rate": 20}, entries)
    assert pick(slip, "regular_hours", "overtime_hours", "gross") == (40.0, 3.0, 890.0)
    assert pick(slip, "income_tax", "net") == (95.8, 726.11)


def test_weekly_cap_without_daily_overtime():
    entries = [{"day": d, "hours": 9} for d in ("mon", "tue", "wed", "thu", "fri")]
    slip = compute_payslip({"rate": 10}, entries)
    assert pick(slip, "regular_hours", "overtime_hours", "gross") == (40.0, 5.0, 475.0)
    assert slip["net"] == 404.74


def test_weekend_hours_are_overtime():
    entries = [{"day": "sat", "hours": 5}, {"day": "sun", "hours": 3},
               {"day": "mon", "hours": 4}]
    slip = compute_payslip({"rate": 10}, entries)
    assert pick(slip, "regular_hours", "overtime_hours", "gross") == (4.0, 8.0, 160.0)
    assert pick(slip, "income_tax", "social", "medicare", "net") == (0.0, 9.92, 2.32, 147.76)


def test_split_shifts_on_same_day_are_summed():
    entries = [{"day": "mon", "hours": 6}, {"day": "mon", "hours": 6}]
    slip = compute_payslip({"rate": 10}, entries)
    assert pick(slip, "regular_hours", "overtime_hours", "gross") == (10.0, 2.0, 130.0)


def test_holiday_double_pay_and_sick_cap():
    entries = [
        {"day": "mon", "hours": 8, "kind": "holiday"},
        {"day": "tue", "hours": 10, "kind": "sick"},
        {"day": "wed", "hours": 10, "kind": "sick"},
        {"day": "thu", "hours": 8},
    ]
    slip = compute_payslip({"rate": 15}, entries)
    assert pick(slip, "regular_hours", "gross", "income_tax", "net") == (8.0, 600.0, 48.92, 505.18)


def test_salaried_with_leave_pension_union_allowance():
    employee = {"id": "s1", "type": "salaried", "salary": 104000,
                "pension_pct": 5, "union": True, "allowances": 1}
    slip = compute_payslip(employee, [{"day": "mon", "hours": 8, "kind": "leave"}])
    assert pick(slip, "gross", "pension", "union_dues") == (1600.0, 80.0, 12.5)
    assert pick(slip, "income_tax", "social", "medicare", "net") == (214.05, 99.2, 23.2, 1171.05)


def test_salaried_ignores_non_leave_entries():
    slip = compute_payslip({"type": "salaried", "salary": 52000}, WEEK)
    assert slip["gross"] == 1000.0
    assert pick(slip, "regular_hours", "overtime_hours") == (0.0, 0.0)


def test_leave_cannot_make_gross_negative():
    slip = compute_payslip({"type": "salaried", "salary": 1000},
                           [{"day": "mon", "hours": 80, "kind": "leave"}])
    assert pick(slip, "gross", "income_tax", "net") == (0.0, 0.0, 0.0)


def test_pension_capped_social_cap_and_garnishment():
    employee = {"rate": 30, "pension_pct": 15, "garnishment": 1000}
    slip = compute_payslip(employee, WEEK, period="biweekly", ytd_gross=149500)
    assert pick(slip, "period", "gross", "pension") == ("biweekly", 1200.0, 120.0)
    assert pick(slip, "income_tax", "social", "medicare") == (83.45, 31.0, 17.4)
    assert pick(slip, "garnishment", "net") == (237.04, 711.11)


def test_social_zero_above_cap_monthly():
    slip = compute_payslip({"type": "salaried", "salary": 52000}, [],
                           period="monthly", ytd_gross=200000)
    assert pick(slip, "gross", "income_tax", "social", "net") == (4333.33, 520.0, 0.0, 3750.5)


def test_top_band_and_small_garnishment():
    slip = compute_payslip({"type": "salaried", "salary": 300000, "garnishment": 50},
                           [], period="monthly")
    assert pick(slip, "gross", "income_tax", "social") == (25000.0, 6816.67, 1550.0)
    assert pick(slip, "garnishment", "net") == (50.0, 16220.83)


def test_union_dues_waived_when_pay_too_small():
    slip = compute_payslip({"rate": 10, "union": True}, [{"day": "mon", "hours": 1}])
    assert pick(slip, "gross", "union_dues", "net") == (10.0, 0.0, 9.23)


def test_entries_are_not_mutated():
    entries = [{"day": "mon", "hours": 8}]
    compute_payslip({"rate": 10}, entries)
    assert entries == [{"day": "mon", "hours": 8}]


@pytest.mark.parametrize("employee, entries, kwargs, message", [
    ({"rate": 10}, [], {"period": "daily"}, "pay period"),
    ({"type": "contractor"}, [], {}, "employee type"),
    ({"rate": 0}, [], {}, "positive rate"),
    ({"type": "salaried"}, [], {}, "positive salary"),
    ({"rate": 10}, [{"day": "mon", "hours": 25}], {}, "bad hours"),
    ({"rate": 10}, [{"day": "tue", "hours": -1}], {}, "bad hours"),
    ({"rate": 10}, [{"day": "mon", "hours": 2, "kind": "party"}], {}, "entry kind"),
])
def test_validation_errors(employee, entries, kwargs, message):
    with pytest.raises(ValueError, match=message):
        compute_payslip(employee, entries, **kwargs)
