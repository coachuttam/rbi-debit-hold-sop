"""Policy loading, calendar-day deadlines, working days, and the manual clock."""

from datetime import date, datetime
from pathlib import Path

import pytest

from mule_sop.workflow.calendar import ManualClock, due_after, next_working_day_end
from mule_sop.workflow.policy import load_policy

POLICY = load_policy(Path(__file__).resolve().parents[2] / "configs/policy/india_rbi_2026.yaml")


def test_policy_values_come_from_yaml() -> None:
    t = POLICY.timers
    assert (t.explanation_days, t.decision_days, t.police_window_days) == (7, 7, 30)
    assert POLICY.grievance.resolution_days == 30 and POLICY.hold.default_scope == "amount"
    assert POLICY.approval.rank("senior_officer") > POLICY.approval.rank("officer")


def test_due_after_is_end_of_calendar_day() -> None:
    hold = datetime(2022, 9, 1, 15, 30)
    assert due_after(hold, 7) == datetime(2022, 9, 8, 23, 59, 59, 999999)


def test_physical_notice_skips_weekend_and_holidays() -> None:
    cal = POLICY.calendar
    friday = datetime(2022, 9, 2, 10)
    assert next_working_day_end(friday, cal).date() == date(2022, 9, 5)  # Monday
    before_dussehra = datetime(2022, 10, 4, 10)  # Tue; Wed 5 Oct is a listed holiday
    assert next_working_day_end(before_dussehra, cal).date() == date(2022, 10, 6)


def test_manual_clock_never_goes_back() -> None:
    clock = ManualClock(datetime(2022, 9, 1))
    clock.advance(days=2)
    assert clock.now() == datetime(2022, 9, 3)
    with pytest.raises(ValueError):
        clock.set(datetime(2022, 9, 2))
