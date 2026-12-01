"""RBI rules verified by the owner against the official PDF (RBI/2026-27/311, cl. 68 and
50(1A)); every value comes from the policy YAML (ADR-049)."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
import yaml

from mule_sop.app.data import deadline_basis, grievance_mis
from mule_sop.reporting.notices import load_bank, render_update
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.engine import SopEngine, SopError, State
from mule_sop.workflow.grievance import GrievanceTracker
from mule_sop.workflow.policy import Policy, load_policy
from mule_sop.workflow.records import case_fields, export_record

ROOT = Path(__file__).resolve().parents[2]
DAY0 = datetime(2022, 9, 1, 10, 0)  # a Thursday
BANK = load_bank(ROOT / "configs/bank.yaml")


def policy_with(tmp_path: Path, section: str = "timers", **values: object) -> Policy:
    data = yaml.safe_load((ROOT / "configs/policy/india_rbi_2026.yaml").read_text())
    data[section] |= values
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(data))
    return load_policy(path)


POLICY = load_policy(ROOT / "configs/policy/india_rbi_2026.yaml")


def at(day: int, hour: int = 0) -> datetime:
    return datetime.combine(DAY0.date() + timedelta(days=day), time(hour))


def go(e: SopEngine, day: int, hour: int = 0) -> None:
    e.clock.set(max(e.clock.now(), at(day)))
    e.tick()
    e.clock.set(at(day, hour))


def held(p: Policy = POLICY, flow: str = "police") -> tuple[SopEngine, str]:
    e = SopEngine(p, ManualClock(DAY0), AuditStore(), lambda a, t: 50_000.0)
    c = e.flag("ACC", flow, "C1", "system", {})  # type: ignore[arg-type]
    e.propose(c.case_id, "analyst-1", 5_000.0, "C1", ["₹5,000 traced from complaint C1"])
    e.approve(c.case_id, "C1", "officer-2", "senior_officer")
    return e, c.case_id


def notices(e: SopEngine, cid: str) -> list[str]:
    return [ev["payload"]["clause"] for ev in e.audit.events(cid)
            if ev["action"] == "CUSTOMER_NOTICE"]  # fmt: skip


# -- 1. clocks: 68(3) explanation from the hold, 68(4) referral from the notice, decision --
def test_three_clocks_and_where_they_start() -> None:
    e, cid = held()
    go(e, 1, hour=9)
    e.send_notice(cid, "sms", "system")  # notice a day after the hold
    d = e.case(cid).deadlines
    assert d["explanation"].date() == (DAY0 + timedelta(days=7)).date()  # hold + 7
    assert d["no_response_referral"].date() == (at(1) + timedelta(days=7)).date()  # notice + 7
    go(e, 8, hour=12)  # past hold + 7, before notice + 7: not yet referred
    assert e.case(cid).state == State.AWAITING_EXPLANATION
    go(e, 9)  # past notice + 7 with no response: referred (68(4))
    assert e.case(cid).state == State.EDD_IN_PROGRESS


def test_decision_clock_starts_at_the_explanation() -> None:
    e, cid = held()
    e.send_notice(cid, "sms", "system")
    go(e, 3, hour=10)
    e.receive_explanation(cid, "genuine", "customer")
    assert e.case(cid).deadlines["decision"].date() == (at(3) + timedelta(days=7)).date()


def test_referral_clock_follows_the_policy_file(tmp_path: Path) -> None:
    e, cid = held(policy_with(tmp_path, no_response_referral_days=3))
    e.send_notice(cid, "sms", "system")
    go(e, 4)
    assert e.case(cid).state == State.EDD_IN_PROGRESS  # referred after 3 days, not 7


# -- 2. notice basis labels --------------------------------------------------------------
def test_notice_basis_says_bank_policy_for_digital(tmp_path: Path) -> None:
    digital = deadline_basis("notice", {"digital_contact": True}, POLICY)
    assert digital.startswith("bank policy (4 h)") and "promptly" in digital
    physical = deadline_basis("notice", {"digital_contact": False}, POLICY)
    assert "end of the next working day" in physical
    p = policy_with(tmp_path, section="notice", digital_deadline_hours=2)
    assert deadline_basis("notice", {"digital_contact": True}, p).startswith("bank policy (2 h)")


# -- 4. referral target -----------------------------------------------------------------
def test_referral_names_the_jurisdictional_police_authority() -> None:
    import sys

    sys.path.insert(0, str(ROOT / "tests" / "reporting"))
    from test_str_draft import package

    from mule_sop.reporting.referral import to_markdown

    text = to_markdown(package())
    assert "Referred to: Jurisdictional Police Authority" in text
    assert "NCRP-CFCFRMS" in text and "servicing branch" in text


# -- 5. customer notices at hold, decision, direction, day-31 outcome ---------------------
def test_customer_notice_at_hold_and_decision() -> None:
    e, cid = held()
    e.send_notice(cid, "sms", "system")
    e.receive_explanation(cid, "genuine", "customer")
    e.decide(cid, "release", "officer-2")
    assert notices(e, cid) == ["68(3)", "68(5)"]


def test_customer_notice_on_a_direction_and_on_the_day_31_outcome() -> None:
    e, cid = held()
    e.send_notice(cid, "sms", "system")
    go(e, 9)  # referred
    e.authority_direction(cid, "continue", "court:SIM-HC", "legal-1")
    assert notices(e, cid)[-1] == "68(7)"
    e2, cid2 = held()
    e2.send_notice(cid2, "sms", "system")
    go(e2, 9)
    e2.record_edd(cid2, True, "edd-team")
    go(e2, 9 + 31)
    assert notices(e2, cid2)[-1] == "68(8)" and e2.case(cid2).state == State.RELEASED


@pytest.mark.parametrize("kind", ["decision", "direction", "outcome"])
def test_update_notices_carry_the_officer_contact(kind: str) -> None:
    n = render_update("sms", BANK, "C1", "ACC-0228", kind, "hold continues")
    assert "hold continues" in n.body and BANK.nodal_officer.email in n.body
    assert "a/c XX0228" in n.body


# -- 6. direction sources ----------------------------------------------------------------
@pytest.mark.parametrize("authority", ["police:PS-1", "court:HC", "tribunal:DRT",
                                       "competent_authority:ED"])  # fmt: skip
def test_directions_from_listed_authorities_are_followed(authority: str) -> None:
    e, cid = held()
    e.authority_direction(cid, "release", authority, "legal-1")
    assert e.case(cid).state == State.RELEASED


def test_directions_from_anyone_else_are_refused(tmp_path: Path) -> None:
    e, cid = held()
    with pytest.raises(SopError, match="68\\(7\\)"):
        e.authority_direction(cid, "release", "bank:branch-head", "legal-1")
    e2, cid2 = held(policy_with(tmp_path, section="directions", sources=["court"]))
    with pytest.raises(SopError):
        e2.authority_direction(cid2, "release", "police:PS-1", "legal-1")


# -- 7. records under 50(1A) -------------------------------------------------------------
def test_record_export_has_every_50_1a_item(tmp_path: Path) -> None:
    e, cid = held()
    e.send_notice(cid, "sms", "system")
    e.receive_explanation(cid, "partial", "customer")
    e.decide(cid, "continue", "officer-2")  # referred
    e.authority_direction(cid, "release", "police:PS-1", "legal-1")
    rec = export_record(case_fields(e.case(cid)), e.audit.events(cid), 5)
    assert rec["hold_source"] == "authority request"
    assert rec["holds"][0]["hold_date"].startswith("2022-09-01")
    assert rec["holds"][0]["release_date"] is not None
    assert rec["reasons"] == ["₹5,000 traced from complaint C1"]
    kinds = [c["action"] for c in rec["correspondence"]]
    assert kinds.count("CUSTOMER_NOTICE") == 3  # hold, decision, direction
    assert any(k.endswith("->UNDER_DECISION") for k in kinds)  # the explanation
    assert any(k.endswith("->REFERRED") for k in kinds)  # the report to the police
    assert rec["retain_until"].startswith("2027-09-01")  # 5 years from the hold
    bank, bcid = held(flow="bank")
    assert export_record(case_fields(bank.case(bcid)), [], 7)["hold_source"] == "own accord"
    assert export_record(case_fields(bank.case(bcid)), [], 7)["retain_until"].startswith("2029")


# -- 8. grievances 68(9) -------------------------------------------------------------------
def test_grievance_is_acknowledged_on_receipt_and_counted_in_the_mis() -> None:
    audit = AuditStore()
    clock = ManualClock(DAY0)
    g = GrievanceTracker(POLICY, clock, audit).file("CASE1", "release my funds")
    assert g.acknowledged == g.received
    assert [ev["action"] for ev in audit.events("CASE1")] == [
        "GRIEVANCE_RECEIVED",
        "GRIEVANCE_ACKNOWLEDGED",
    ]
    items = [vars(g) | {"resolved": None},
             {"received": DAY0, "acknowledged": DAY0, "resolved": DAY0 + timedelta(days=4),
              "missed": False}]  # fmt: skip
    mis = grievance_mis(items)
    assert mis == {"filed": 2, "acknowledged_on_receipt": 2, "resolved": 1,
                   "resolved_in_time": 1, "missed": 0, "open": 1,
                   "median_days_to_resolve": 4.0}  # fmt: skip
