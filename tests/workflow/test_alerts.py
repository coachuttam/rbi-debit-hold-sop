"""Escalations and release-risk alerts (ADR-041)."""

from datetime import datetime, time, timedelta
from pathlib import Path

from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.engine import SopEngine, State, load_ops
from mule_sop.workflow.grievance import GrievanceTracker
from mule_sop.workflow.policy import load_policy

ROOT = Path(__file__).resolve().parents[2]
POLICY = load_policy(ROOT / "configs/policy/india_rbi_2026.yaml")
OPS = load_ops(ROOT / "configs/workflow.yaml")
DAY0 = datetime(2022, 9, 1, 10, 0)


def start_of(day: int) -> datetime:
    return datetime.combine(DAY0.date() + timedelta(days=day), time.min)


def engine() -> SopEngine:
    return SopEngine(POLICY, ManualClock(DAY0), AuditStore(), lambda a, t: 50_000.0, OPS)


def go(e: SopEngine, day: int) -> None:
    e.clock.set(max(e.clock.now(), start_of(day)))
    e.tick()


def held(e: SopEngine, score: float = 0.9) -> str:
    case = e.flag("ACC", "police", "C1", "system", {}, score=score)
    e.propose(case.case_id, "analyst-1", 5_000.0, "C1", [])
    e.approve(case.case_id, "C1", "officer-2", "senior_officer")
    e.send_notice(case.case_id, "sms", "system")
    return case.case_id


def names(e: SopEngine, cid: str) -> list[str]:
    return [a for a, _ in e.case(cid).alerts]


def test_decision_escalates_on_its_last_day_only() -> None:
    e = engine()
    cid = held(e)
    e.clock.set(start_of(1) + timedelta(hours=10))
    e.receive_explanation(cid, "genuine", "customer")  # decision due end of day 8
    go(e, 7)
    assert names(e, cid) == []  # two days left
    go(e, 8)
    assert names(e, cid) == ["escalation:decision"]
    e.clock.set(start_of(8) + timedelta(hours=9))
    e.decide(cid, "release", "officer-2")
    assert not e.case(cid).missed  # escalated in time, then acted on


def test_release_risk_alerts_on_day_20_and_25_after_referral() -> None:
    e = engine()
    cid = held(e)
    go(e, 8)  # no explanation: referred at the start of day 8
    assert e.case(cid).state == State.EDD_IN_PROGRESS
    go(e, 8 + 19)
    assert not any(n.startswith("release_risk") for n in names(e, cid))
    go(e, 8 + 20)
    assert "release_risk:day20" in names(e, cid)
    go(e, 8 + 25)
    assert "release_risk:day25" in names(e, cid)


def test_no_release_risk_alert_for_low_score_or_after_direction() -> None:
    e = engine()
    low = held(e, score=0.2)
    go(e, 8 + 26)
    assert not any(n.startswith("release_risk") for n in names(e, low))
    e2 = engine()
    cid = held(e2)
    go(e2, 8 + 10)
    e2.authority_direction(cid, "continue", "police", "legal-1")
    go(e2, 8 + 26)
    assert not any(n.startswith("release_risk") for n in names(e2, cid))


def test_grievance_escalates_on_its_last_day() -> None:
    clock = ManualClock(DAY0)
    audit = AuditStore()
    t = GrievanceTracker(POLICY, clock, audit, timedelta(hours=OPS.escalate_within_hours))
    g = t.file("C1", "help")
    clock.set(start_of(29))
    t.tick()
    assert not g.escalated
    clock.set(start_of(30))
    t.tick()
    assert g.escalated and not g.missed


def test_digital_notice_is_due_in_4_hours_and_escalated_at_2() -> None:
    e = engine()
    case = e.flag("ACC", "police", "C1", "system", {}, digital_contact=True)
    e.propose(case.case_id, "analyst-1", 5_000.0, "C1", [])
    e.approve(case.case_id, "C1", "officer-2", "senior_officer")  # hold at DAY0 10:00
    e.clock.set(DAY0 + timedelta(hours=1, minutes=59))
    e.poll()
    assert names(e, case.case_id) == []
    e.clock.set(DAY0 + timedelta(hours=2))
    e.poll()
    assert names(e, case.case_id) == ["escalation:notice"]
    e.clock.set(DAY0 + timedelta(hours=3, minutes=59))
    e.send_notice(case.case_id, "sms", "system")
    assert not e.case(case.case_id).missed  # within the 4-hour "promptly" window (R4)


def test_digital_notice_after_4_hours_is_missed() -> None:
    e = engine()
    case = e.flag("ACC", "police", "C1", "system", {}, digital_contact=True)
    e.propose(case.case_id, "analyst-1", 5_000.0, "C1", [])
    e.approve(case.case_id, "C1", "officer-2", "senior_officer")
    e.clock.set(DAY0 + timedelta(hours=4, minutes=5))
    e.send_notice(case.case_id, "sms", "system")
    assert e.case(case.case_id).missed == ["notice"]


def test_reminders_on_day_4_and_6_of_the_window() -> None:
    e = engine()
    cid = held(e)  # hold + notice on day 0
    go(e, 3)
    assert e.case(cid).reminders == []
    go(e, 4)
    go(e, 6)
    assert [d for d, _ in e.case(cid).reminders] == [4, 6]
    actions = [r["action"] for r in e.audit.events(cid)]
    assert actions.count("REMINDER_SENT") == 2


def test_no_reminder_after_the_customer_explains() -> None:
    e = engine()
    cid = held(e)
    e.clock.set(start_of(2) + timedelta(hours=9))
    e.receive_explanation(cid, "genuine", "customer")
    go(e, 6)
    assert e.case(cid).reminders == []


def test_day_25_alert_only_if_day_20_not_acted_on() -> None:
    e = engine()
    cid = held(e)
    go(e, 8)  # referred
    go(e, 8 + 20)
    e.act_on_alert(cid, "release_risk:day20", "chased police", "officer-2")
    go(e, 8 + 25)
    assert [n for n in names(e, cid) if n.startswith("release_risk")] == ["release_risk:day20"]
