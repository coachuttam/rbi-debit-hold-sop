"""SOP engine: deadline edges, maker-checker, ledger, authority directions (DESIGN.md §4)."""

from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.engine import SopEngine, SopError, State
from mule_sop.workflow.policy import Policy, load_policy

POLICY = load_policy(Path(__file__).resolve().parents[2] / "configs/policy/india_rbi_2026.yaml")
DAY0 = datetime(2022, 9, 1, 10, 0)  # a Thursday


def engine(policy: Policy = POLICY, balances: dict[str, float] | None = None) -> SopEngine:
    balances = balances or {"ACC": 50_000.0}
    return SopEngine(policy, ManualClock(DAY0), AuditStore(), lambda a, _t: balances.get(a, 0.0))


def held(e: SopEngine, digital: bool = True, source: str = "C1", amount: float = 5_000.0) -> str:
    case = e.flag("ACC", "police", source, "system", {}, digital_contact=digital)
    e.propose(case.case_id, "analyst-1", amount, source, ["traced"])
    e.approve(case.case_id, source, "officer-2", "senior_officer")
    return case.case_id


def start_of(day: int) -> datetime:
    return datetime.combine(DAY0.date() + timedelta(days=day), time.min)


def go(e: SopEngine, day: int, hour: int = 12) -> None:
    """Run the start-of-day job for `day`, then move to `hour` that day."""
    e.clock.set(max(e.clock.now(), start_of(day)))
    e.tick()
    e.clock.set(start_of(day) + timedelta(hours=hour))


def referred(e: SopEngine) -> str:
    """A case referred on day 8 for no explanation (due end of day 7)."""
    cid = held(e)
    e.send_notice(cid, "sms", "system")
    go(e, 8, hour=0)
    assert e.case(cid).state == State.EDD_IN_PROGRESS
    return cid


# -- explanation deadline (R5, R7): day 6 / 7 in time, day 8 late --------------------
@pytest.mark.parametrize(("day", "in_time"), [(6, True), (7, True), (8, False)])
def test_explanation_deadline_edges(day: int, in_time: bool) -> None:
    e = engine()
    cid = held(e)
    e.send_notice(cid, "sms", "system")
    go(e, day, hour=23)
    assert e.receive_explanation(cid, "genuine", "customer") is in_time
    expected = State.UNDER_DECISION if in_time else State.EDD_IN_PROGRESS  # day 8: referred (R7)
    assert e.case(cid).state == expected


def test_explanation_window_can_start_from_notice() -> None:
    timers = POLICY.timers.model_copy(update={"explanation_starts_from": "notice"})
    e = engine(POLICY.model_copy(update={"timers": timers}))
    cid = held(e, digital=False)
    go(e, 1, hour=9)
    e.send_notice(cid, "letter", "branch")  # physical, day 1
    go(e, 8, hour=20)  # 7 days after the notice
    assert e.receive_explanation(cid, "partial", "customer")


# -- decision deadline (R6): 6 / 7 days after the explanation fine, 8 missed ----------
@pytest.mark.parametrize(("after", "missed"), [(6, False), (7, False), (8, True)])
def test_decision_deadline_edges(after: int, missed: bool) -> None:
    e = engine()
    cid = held(e)
    e.send_notice(cid, "sms", "system")
    go(e, 1)
    e.receive_explanation(cid, "genuine", "customer")
    go(e, 1 + after)
    e.decide(cid, "release", "officer-2")
    assert ("decision" in e.case(cid).missed) is missed
    assert e.case(cid).state == State.RELEASED


# -- release deadline (R10): day 30 still held, day 31 released, day 32 too ----------
RELEASE_EDGES = [(30, State.EDD_IN_PROGRESS), (31, State.RELEASED), (32, State.RELEASED)]


@pytest.mark.parametrize(("after", "state"), RELEASE_EDGES)
def test_release_deadline_edges(after: int, state: State) -> None:
    e = engine()
    cid = referred(e)  # referral at the start of day 8
    e.record_edd(cid, True, "edd-team")
    go(e, 8 + after, hour=0)
    assert e.case(cid).state == state


def test_direction_on_day_30_continues_and_edd_failure_goes_inoperative() -> None:
    e = engine()
    cid = referred(e)
    go(e, 8 + 30, hour=18)
    e.authority_direction(cid, "continue", "police:PS-SIM-1", "officer-2")
    assert e.case(cid).state == State.CONTINUED_BY_ORDER
    e2 = engine()
    cid2 = referred(e2)
    e2.record_edd(cid2, False, "edd-team")
    go(e2, 8 + 31, hour=0)
    assert e2.case(cid2).state == State.INOPERATIVE_RULES  # R10


def test_unfinished_edd_on_day_31_escalates_to_decision_required() -> None:
    # ADR-048: was "stays EDD_IN_PROGRESS forever"; now escalated for a human decision
    e = engine()
    cid = referred(e)
    go(e, 8 + 31, hour=0)
    case = e.case(cid)
    assert case.state == State.DECISION_REQUIRED and "edd" in case.missed
    assert "escalation:edd_unfinished" in [a for a, _ in case.alerts]
    assert case.active_total() == 5_000.0  # still held until someone decides
    e.record_edd(cid, True, "edd-team")  # the late EDD result settles R10 at once
    assert case.state == State.RELEASED


def test_late_unsatisfactory_edd_goes_inoperative() -> None:
    e = engine()
    cid = referred(e)
    go(e, 8 + 31, hour=0)
    e.record_edd(cid, False, "edd-team")
    assert e.case(cid).state == State.INOPERATIVE_RULES


@pytest.mark.parametrize(("rule", "state"), [("release", State.RELEASED),
                                             ("inoperative_account_rules",
                                              State.INOPERATIVE_RULES)])  # fmt: skip
def test_unfinished_edd_rule_is_configurable_in_the_policy(rule: str, state: State) -> None:
    timers = POLICY.timers.model_copy(update={"on_edd_unfinished": rule})
    e = engine(POLICY.model_copy(update={"timers": timers}))
    cid = referred(e)
    go(e, 8 + 31, hour=0)
    assert e.case(cid).state == state


def test_day_31_release_with_another_line_continued_ends_continued_by_order() -> None:
    e = engine(balances={"ACC": 10_000.0})
    cid = referred(e)  # C1: 5,000
    e.propose(cid, "analyst-1", 2_000.0, "C2", ["traced"])
    e.approve(cid, "C2", "officer-2", "senior_officer")
    go(e, 12)
    e.authority_direction(cid, "continue", "police:PS-A", "legal-1", source_id="C1")
    e.record_edd(cid, True, "edd-team")
    go(e, 8 + 31, hour=0)  # R10: C2 released, but C1 was continued by order
    case = e.case(cid)
    assert {x.source_id: x.status for x in case.lines} == {"C1": "continued", "C2": "released"}
    assert case.state == State.CONTINUED_BY_ORDER


# -- notice deadline (R4) -----------------------------------------------------------------
def test_physical_notice_due_end_of_next_working_day() -> None:
    e = engine()
    cid = held(e, digital=False)  # Thursday -> due end of Friday
    go(e, 1, hour=17)
    e.send_notice(cid, "letter", "branch")
    assert not e.case(cid).missed
    e2 = engine()
    cid2 = held(e2, digital=False)
    go(e2, 2)  # Saturday's job: Friday has ended
    assert "notice" in e2.case(cid2).missed


# -- maker-checker (R2, R3) --------------------------------------------------------------
def test_maker_cannot_approve_and_level_is_enforced() -> None:
    e = engine()
    case = e.flag("ACC", "bank", "ALERT1", "system", {})
    e.propose(case.case_id, "analyst-1", 1_000.0, "ALERT1", ["score 0.9"])
    with pytest.raises(SopError, match="R2"):
        e.approve(case.case_id, "ALERT1", "analyst-1", "senior_officer")
    with pytest.raises(SopError, match="senior_officer"):
        e.approve(case.case_id, "ALERT1", "officer-9", "officer")
    assert e.case(case.case_id).state == State.PROPOSED


def test_account_level_hold_needs_reason_and_second_approver() -> None:
    e = engine()
    case = e.flag("ACC", "police", "C1", "system", {})
    with pytest.raises(SopError, match="reason"):
        e.propose(case.case_id, "analyst-1", 9_000.0, "C1", [], scope="account")
    e.propose(
        case.case_id, "analyst-1", 9_000.0, "C1", [], scope="account", scope_reason="ring hub"
    )
    assert e.approve(case.case_id, "C1", "officer-2", "senior_officer") == 0.0
    assert e.case(case.case_id).state == State.PROPOSED  # waiting for the second approver
    with pytest.raises(SopError):
        e.approve(case.case_id, "C1", "officer-2", "senior_officer")
    assert e.approve(case.case_id, "C1", "head-3", "branch_head") == 9_000.0
    assert e.case(case.case_id).state == State.HOLD_PLACED


# -- per-complaint ledger --------------------------------------------------------------------
def test_ledger_never_exceeds_balance_and_releases_per_complaint() -> None:
    e = engine(balances={"ACC": 10_000.0})
    cid = held(e, source="C1", amount=8_000.0)
    again = e.flag("ACC", "police", "C2", "system", {})
    assert again.case_id == cid  # same open case
    e.propose(cid, "analyst-1", 5_000.0, "C2", ["traced"])
    assert e.approve(cid, "C2", "officer-2", "senior_officer") == 2_000.0  # capped
    assert e.case(cid).active_total() == 10_000.0
    e.release_source(cid, "C1", "officer-2")
    assert e.case(cid).state == State.HOLD_PLACED and e.case(cid).active_total() == 2_000.0
    e.release_source(cid, "C2", "officer-2")
    assert e.case(cid).state == State.RELEASED


def test_direction_per_complaint_keeps_other_lines_held() -> None:
    e = engine(balances={"ACC": 10_000.0})
    cid = referred(e)  # C1: 5,000, referred on day 8
    e.propose(cid, "analyst-1", 8_000.0, "C2", ["traced"])
    assert e.approve(cid, "C2", "officer-2", "senior_officer") == 5_000.0  # ledger cap
    go(e, 12)
    e.authority_direction(cid, "release", "police:PS-A", "legal-1", source_id="C1")
    case = e.case(cid)
    assert case.state == State.EDD_IN_PROGRESS and case.active_total() == 5_000.0
    go(e, 15)
    e.authority_direction(cid, "continue", "police:PS-B", "legal-1", source_id="C2")
    assert case.state == State.CONTINUED_BY_ORDER
    assert {x.source_id: x.status for x in case.lines} == {"C1": "released", "C2": "continued"}


def test_last_line_released_after_another_continued_stays_continued_by_order() -> None:
    e = engine(balances={"ACC": 10_000.0})
    cid = referred(e)
    e.propose(cid, "analyst-1", 1_000.0, "C2", ["traced"])
    e.approve(cid, "C2", "officer-2", "senior_officer")
    e.authority_direction(cid, "continue", "police:PS-A", "legal-1", source_id="C1")
    e.authority_direction(cid, "release", "police:PS-B", "legal-1", source_id="C2")
    assert e.case(cid).state == State.CONTINUED_BY_ORDER


def test_direction_for_a_line_no_longer_held_closes_as_before() -> None:
    e = engine()
    cid = referred(e)
    e.record_edd(cid, True, "edd-team")
    go(e, 8 + 31, hour=0)  # R10 release
    e.authority_direction(cid, "continue", "police:PS-A", "legal-1", source_id="C1")
    assert e.case(cid).state == State.CONTINUED_BY_ORDER  # recorded; nothing held
    assert e.case(cid).lines[0].status == "released"


def test_no_balance_means_nothing_held() -> None:
    e = engine(balances={"ACC": 0.0})
    case = e.flag("ACC", "police", "C1", "system", {})
    e.propose(case.case_id, "analyst-1", 5_000.0, "C1", [])
    assert e.approve(case.case_id, "C1", "officer-2", "senior_officer") == 0.0
    assert e.case(case.case_id).state == State.CLOSED_NO_ACTION


# -- authority direction from any state (R11) ----------------------------------------------
def to_state(e: SopEngine, target: State) -> str:
    case = e.flag("ACC", "police", "C1", "system", {})
    cid = case.case_id
    if target == State.FLAGGED:
        return cid
    e.propose(cid, "analyst-1", 5_000.0, "C1", [])
    if target == State.PROPOSED:
        return cid
    if target == State.CLOSED_NO_ACTION:
        e.reject(cid, "C1", "officer-2", "weak link")
        return cid
    e.approve(cid, "C1", "officer-2", "senior_officer")
    if target == State.HOLD_PLACED:
        return cid
    e.send_notice(cid, "sms", "system")
    if target == State.AWAITING_EXPLANATION:
        return cid
    if target == State.INOPERATIVE_RULES:
        go(e, 8, hour=0)
        e.record_edd(cid, False, "edd")
        go(e, 39, hour=0)
        return cid
    e.receive_explanation(cid, "partial", "customer")
    if target == State.UNDER_DECISION:
        return cid
    e.decide(cid, "release" if target == State.RELEASED else "continue", "officer-2")
    return cid


@pytest.mark.parametrize(
    "start",
    [State.FLAGGED, State.PROPOSED, State.CLOSED_NO_ACTION, State.HOLD_PLACED,
     State.AWAITING_EXPLANATION, State.UNDER_DECISION, State.EDD_IN_PROGRESS,
     State.RELEASED, State.INOPERATIVE_RULES],
)  # fmt: skip
def test_authority_direction_from_any_state(start: State) -> None:
    e = engine()
    cid = to_state(e, start)
    assert e.case(cid).state == start
    e.authority_direction(cid, "continue", "court:SIM-HC", "legal-1")
    assert e.case(cid).state == State.CONTINUED_BY_ORDER
    actions = [r["action"] for r in e.audit.events(cid)]
    assert actions[-1] == "CUSTOMER_NOTIFIED_OF_DIRECTION" and e.audit.verify()


def test_illegal_transition_is_refused() -> None:
    e = engine()
    cid = held(e)
    with pytest.raises(KeyError):
        e.decide(cid, "release", "officer-2")  # no explanation yet: no decision deadline
