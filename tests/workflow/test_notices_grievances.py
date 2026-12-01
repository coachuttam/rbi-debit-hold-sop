"""Notices (E, R4) and grievances (H, R13)."""

from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

from mule_sop.reporting.notices import load_bank, render_direction_notice, render_notice
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.grievance import GrievanceTracker
from mule_sop.workflow.policy import load_policy

ROOT = Path(__file__).resolve().parents[2]
POLICY = load_policy(ROOT / "configs/policy/india_rbi_2026.yaml")
BANK = load_bank(ROOT / "configs/bank.yaml")
DUE = datetime(2022, 9, 8, 23, 59)


@pytest.mark.parametrize("channel", ["sms", "email", "letter"])
def test_every_notice_has_the_required_items(channel: str) -> None:
    n = render_notice(channel, BANK, "CASE000001", "SIM-MULE000123", 32_000.0,  # type: ignore[arg-type]
                      ["₹32,000 traced from complaint SIM-REQ000012 via 1 hop"], DUE,
                      decision_days=POLICY.timers.decision_days)  # fmt: skip
    assert n.includes >= set(POLICY.notice.must_include)
    body = n.body
    assert "SIM-REQ000012" in body  # reasons
    assert BANK.removal_process_url in body  # removal process
    assert BANK.nodal_officer.email in body  # officer contact
    assert "08 Sep 2022" in body and "xplain" in body  # explanation request + due date
    assert "SIM-MULE000123" not in body and "XX0123" in body  # masked account
    if channel == "sms":
        assert len(body) <= 320


def test_placeholders_are_not_real_contacts() -> None:
    assert BANK.nodal_officer.email.endswith(".invalid") and BANK.nodal_officer.phone.startswith(
        "<"
    )


def test_direction_notice() -> None:
    n = render_direction_notice(
        "sms", BANK, "CASE1", "SIM-MULE000123", "police:PS-SIM-1", "continue"
    )
    assert "continue the hold" in n.body and "police:PS-SIM-1" in n.body


def start_of(day: int) -> datetime:
    return datetime.combine(datetime(2022, 9, 1).date() + timedelta(days=day), time.min)


@pytest.mark.parametrize(("day", "late"), [(29, False), (30, False), (31, True)])
def test_grievance_30_day_edges(day: int, late: bool) -> None:
    clock = ManualClock(datetime(2022, 9, 1, 11))
    audit = AuditStore()
    t = GrievanceTracker(POLICY, clock, audit)
    g = t.file("CASE1", "My salary is on hold")
    assert g.acknowledged == g.received  # acknowledged on receipt (R13)
    clock.set(start_of(day))
    t.tick()
    clock.set(start_of(day) + timedelta(hours=10))
    t.resolve(g.grievance_id, "nodal-1", "hold released after review")
    assert g.missed is late
    assert audit.verify()


def test_queue_is_ordered_by_due_date() -> None:
    clock = ManualClock(datetime(2022, 9, 1, 9))
    t = GrievanceTracker(POLICY, clock, AuditStore())
    first = t.file("C1", "a")
    clock.advance(days=2)
    second = t.file("C2", "b")
    assert [g.grievance_id for g in t.queue()] == [first.grievance_id, second.grievance_id]
