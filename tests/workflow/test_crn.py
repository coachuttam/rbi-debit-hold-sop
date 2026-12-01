"""Common random numbers in the 90-day simulation (ADR-050)."""

from __future__ import annotations

import copy
from datetime import timedelta
from pathlib import Path

from mule_sop.config import load_yaml
from mule_sop.workflow.simulate import draw_reply, keyed_rng

ROOT = Path(__file__).resolve().parents[2]
CFG = load_yaml(ROOT / "configs/workflow_sim.yaml")
WINDOW = timedelta(days=7)


def test_a_case_draws_the_same_whatever_order_cases_are_drawn_in() -> None:
    first = [keyed_rng(42, c, "edd").random() for c in ("CASE000001", "CASE000002")]
    second = [keyed_rng(42, c, "edd").random() for c in ("CASE000002", "CASE000001")]
    assert first == second[::-1]
    assert (
        keyed_rng(42, "CASE000001", "edd").random() != keyed_rng(43, "CASE000001", "edd").random()
    )
    assert (
        keyed_rng(42, "CASE000001", "edd").random() != keyed_rng(42, "CASE000001", "reply").random()
    )


def test_reminders_only_change_what_they_act_on() -> None:
    on = CFG
    off = copy.deepcopy(CFG)
    off["reminders"]["enabled"] = False
    probs = CFG["responses"]["genuine"]
    changed = 0
    for i in range(2000):
        cid = f"CASE{i:06d}"
        k_off, d_off = draw_reply(keyed_rng(42, cid, "reply"), probs, off, WINDOW)
        k_on, d_on = draw_reply(keyed_rng(42, cid, "reply"), probs, on, WINDOW)
        if k_off != "none":
            assert k_on == k_off and d_on <= d_off  # a reply stays; it can only come sooner
        else:
            assert k_on == "none" or d_on <= WINDOW  # a non-reply may turn into an on-time reply
        changed += (k_on, d_on) != (k_off, d_off)
    assert 0 < changed < 2000  # the reminders do act on some customers, not all
