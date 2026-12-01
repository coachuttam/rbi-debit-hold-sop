"""R6 and R10 values come from the policy YAML only (ADR-048 B): change the file, change
the behaviour."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path

import yaml

from mule_sop.reporting.notices import load_bank, render_notice
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.engine import SopEngine, State, load_ops
from mule_sop.workflow.policy import Policy, load_policy

ROOT = Path(__file__).resolve().parents[2]
DAY0 = datetime(2022, 9, 1, 10, 0)


def policy_with(tmp_path: Path, **timers: int) -> Policy:
    data = yaml.safe_load((ROOT / "configs/policy/india_rbi_2026.yaml").read_text())
    data["timers"] |= timers
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(data))
    return load_policy(path)


def test_letter_decision_days_follow_the_policy_file(tmp_path: Path) -> None:
    for days in (7, 5):
        p = policy_with(tmp_path, decision_days=days)
        body = render_notice("letter", load_bank(ROOT / "configs/bank.yaml"), "C1", "ACC1", 10.0,
                             ["x"], DAY0, decision_days=p.timers.decision_days).body  # fmt: skip
        assert f"We decide within {days} days" in body


def referred(p: Policy) -> SopEngine:
    e = SopEngine(p, ManualClock(DAY0), AuditStore(), lambda a, t: 50_000.0,
                  load_ops(ROOT / "configs/workflow.yaml"))  # fmt: skip
    c = e.flag("ACC", "police", "C1", "system", {}, score=0.9)
    e.propose(c.case_id, "analyst-1", 5_000.0, "C1", ["traced"])
    e.approve(c.case_id, "C1", "officer-2", "senior_officer")
    e.send_notice(c.case_id, "sms", "system")
    go(e, 8)  # no explanation: referred at the start of day 8
    e.record_edd(c.case_id, True, "edd-team")
    return e


def go(e: SopEngine, day: int) -> None:
    e.clock.set(datetime.combine(DAY0.date() + timedelta(days=day), time.min))
    e.tick()


def test_release_day_and_alert_text_follow_the_policy_file(tmp_path: Path) -> None:
    for window in (30, 20):
        e = referred(policy_with(tmp_path, police_window_days=window))
        cid = "CASE000001"
        go(e, 8 + window)  # last day of the police window: still held
        assert e.case(cid).state == State.EDD_IN_PROGRESS
        go(e, 8 + window + 1)  # R10 release day = window + 1
        assert e.case(cid).state == State.RELEASED
        messages = [ev["payload"].get("message", "") for ev in e.audit.events(cid)]
        assert any(f"day-{window + 1} release" in m for m in messages)
