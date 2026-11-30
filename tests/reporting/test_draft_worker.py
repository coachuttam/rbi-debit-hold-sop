"""Background STR drafting on referral (ADR-043)."""

import sys
from datetime import datetime
from pathlib import Path

from mule_sop.reporting.draft_worker import DraftWorker
from mule_sop.reporting.str_draft import (
    ContextOverflow,
    draft_str,
    load_str_settings,
    ollama_request,
)
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock
from mule_sop.workflow.engine import SopEngine
from mule_sop.workflow.policy import load_policy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from test_str_draft import package  # noqa: E402


def test_referral_queues_a_draft_that_becomes_ready() -> None:
    policy = load_policy(ROOT / "configs/policy/india_rbi_2026.yaml")
    clock = ManualClock(datetime(2022, 9, 1, 10))
    e = SopEngine(policy, clock, AuditStore(), lambda a, t: 50_000.0)

    def chat(_messages: list[dict[str, str]]) -> str:
        return "Victim account SIM-VIC000045 paid ₹25,312.50 to SIM-MULE000123. [F02]"

    worker = DraftWorker(lambda case: package(), load_str_settings(ROOT / "configs/str.yaml"), chat)
    e.listeners.append(worker.on_transition)
    case = e.flag("ACC", "police", "C1", "system", {})
    e.propose(case.case_id, "analyst-1", 5_000.0, "C1", [])
    e.approve(case.case_id, "C1", "officer-2", "senior_officer")
    e.send_notice(case.case_id, "sms", "system")
    assert worker.queued == 0
    clock.set(datetime(2022, 9, 9))
    e.tick()  # no explanation: referred -> draft queued
    worker.wait()
    ready = worker.ready["CASE000007"]
    assert worker.queued == 1 and ready.draft.passes and ready.time_to_ready >= 0


def test_checkpoint_resumes_without_redrafting(tmp_path: Path) -> None:
    settings = load_str_settings(ROOT / "configs/str.yaml")

    def chat(_messages: list[dict[str, str]]) -> str:
        return "Victim account SIM-VIC000045 paid ₹25,312.50 to SIM-MULE000123. [F02]"

    def no_chat(_messages: list[dict[str, str]]) -> str:
        raise AssertionError("a checkpointed case must not be drafted again")

    first = DraftWorker(lambda case: package(), settings, chat, checkpoint=tmp_path)
    first.jobs.put((package(), 0.0))
    first.wait()
    pkg = package()
    assert (tmp_path / f"{pkg.case_id}.json").exists()
    assert not list(tmp_path.glob("*.tmp"))
    second = DraftWorker(lambda case: package(), settings, no_chat, checkpoint=tmp_path)
    second.jobs.put((pkg, 0.0))
    second.wait()
    again = second.ready[pkg.case_id]
    assert again.resumed and again.draft == first.ready[pkg.case_id].draft


def test_request_uses_small_context_and_unloads_model() -> None:
    s = load_str_settings(ROOT / "configs/str.yaml")
    body = ollama_request([{"role": "user", "content": "x"}], s.model, s)
    assert body["options"] == {"num_ctx": 4096} and body["keep_alive"] == 0
    assert body["stream"] is False


def test_context_overflow_falls_back_to_template_grounds() -> None:
    def overflow(_messages: list[dict[str, str]]) -> str:
        raise ContextOverflow("4096 tokens used of num_ctx 4096")

    d = draft_str(package(), load_str_settings(ROOT / "configs/str.yaml"), overflow)
    assert d.source == "template" and d.grounds


def test_checkpoint_ignored_when_settings_change(tmp_path: Path) -> None:
    s = load_str_settings(ROOT / "configs/str.yaml")
    seen: list[bool] = []

    def chat(_messages: list[dict[str, str]]) -> str:
        return "Victim account SIM-VIC000045 paid ₹25,312.50 to SIM-MULE000123. [F02]"

    first = DraftWorker(lambda c: package(), s, chat, checkpoint=tmp_path)
    first.jobs.put((package(), 0.0))
    first.wait()
    bigger = s.model_copy(update={"num_ctx": 8192})
    second = DraftWorker(
        lambda c: package(),
        bigger,
        chat,
        checkpoint=tmp_path,
        on_ready=lambda r: seen.append(r.resumed),
    )
    second.jobs.put((package(), 0.0))
    second.wait()
    assert seen == [False]  # redrafted, and on_ready ran for it
