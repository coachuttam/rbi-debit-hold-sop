"""Demo app loaders and a smoke render of every page on a tiny fixture bundle (ADR-047)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from mule_sop.app.data import (
    BANNER,
    EVIDENCE,
    BundleMissing,
    evidence,
    load_bundle,
    safe_source,
    section,
    str_files,
    totals,
)
from mule_sop.app.prepare import demo_picks

T = "2022-09-02T10:00:00"


def hold(account: str, amount: float, innocent: bool, flagged: bool) -> dict[str, Any]:
    return {"account_id": account, "amount": amount, "innocent": innocent,
            "likely_innocent": flagged, "confidence": 0.85, "trace_path": ["M1", account],
            "reasons": ["traced"], "scope": "amount"}  # fmt: skip


def view(ours: list[dict[str, Any]], naive: list[dict[str, Any]]) -> dict[str, Any]:
    edge = {"txn_id": "T1", "src": "VIC1", "dst": "M1", "amount": 50_000.0, "ts": T}
    return {"until": T, "victim_edge": edge, "ours": ours,
            "ours_edges": [{"src": "M1", "dst": "M2"}], "naive": naive,
            "naive_edges": [edge, {"txn_id": "T2", "src": "M1", "dst": "SHOP", "amount": 1.0,
                                   "ts": T}]}  # fmt: skip


CASE = {
    "case_id": "CASE000001", "account_id": "M1", "flow": "police", "state": "REFERRED",
    "score": 0.85, "digital_contact": True, "account_age_days": 12, "group": "mule",
    "response": "none", "times": {"hold": T, "notice": T, "referral": "2022-09-10T00:00:00"},
    "deadlines": {"explanation": "2022-09-09T23:59:59", "police_window": "2022-10-10T23:59:59"},
    "close_reason": None, "missed": [], "edd_satisfactory": None,
    "lines": [{"source_id": "REQ1", "amount": 20_000.0, "placed_at": T, "status": "active",
               "closed_at": None}],
    "alerts": [{"name": "release_risk:day20", "at": "2022-09-30T00:00:00"}], "acted": {},
    "reminders": [{"day": 4, "at": "2022-09-06T09:00:00"}],
    "history": [{"at": T, "from": "FLAGGED", "to": "PROPOSED"}],
    "sources": [{"kind": "police", "request_id": "REQ1", "amount": 20_000.0, "confidence": 0.85,
                 "trace_path": ["M1"], "reasons": ["₹20,000 traced from complaint REQ1."]}],
}  # fmt: skip
LATE_OK = view([hold("M2", 5.0, True, True)], [hold("SHOP", 9.0, True, False)] * 2)
LATE_BAD = view([hold("M3", 5.0, True, False)], [hold("SHOP", 9.0, True, False)] * 5)
REQUESTS = [
    {"request_id": "REQ1", "txn_id": "T1", "reported_amount": 50_000.0, "txn_ts": T,
     "received_ts": T, "receipt": view([hold("M1", 20_000.0, False, False)], []),
     "late": LATE_OK},
    {"request_id": "REQ2", "txn_id": "T9", "reported_amount": 1.0, "txn_ts": T,
     "received_ts": T, "receipt": view([], []), "late": LATE_BAD},
]  # fmt: skip
CLAIMS = "# Sensitivity\n\n## x\n\n| a |\n\n## Claims we can make\n\n- Capture 80%.\n\n## Runs\n"


@pytest.fixture
def out(tmp_path: Path) -> Path:
    app = tmp_path / "app"
    app.mkdir()
    meta = {"seed": 42, "start": "2022-09-01", "horizon_days": 90, "generated": "now",
            "audit_path": str(app / "none.sqlite"), "summary": {},
            "demo": {"case_id": "CASE000001", "late_request_id": "REQ1",
                     "late_days": 7}}  # fmt: skip
    for name, data in (("cases", [CASE]), ("requests", REQUESTS), ("meta", meta)):
        (app / f"{name}.json").write_text(json.dumps(data))
    (tmp_path / "sensitivity").mkdir()
    (tmp_path / "sensitivity" / "report.md").write_text(CLAIMS)
    ckpt = tmp_path / "str" / "checkpoints"
    ckpt.mkdir(parents=True)
    draft = {"model": "m", "source": "llm", "seconds": 3.0, "facts_section": ["Fact. [F01]"],
             "grounds": [], "check_note_violations": [],
             "checks": [{"sentence": "Clean. [F01]", "problems": [], "cited": True},
                        {"sentence": "Odd claim.", "problems": ["uncited"],
                         "cited": False}]}  # fmt: skip
    (ckpt / "CASE000001.json").write_text(json.dumps({"package": {}, "draft": draft}))
    (tmp_path / "str" / "CASE000001_referral.md").write_text("# Referral")
    (tmp_path / "str" / "CASE000001_referral.json").write_text(
        json.dumps({"case_id": "CASE000001", "account_id": "M1"})
    )
    return tmp_path


def test_bundle_round_trip_and_missing_bundle_says_how_to_build_it(
    out: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    b = load_bundle(out)
    assert b.case("CASE000001")["account_id"] == "M1" and b.request("REQ2")["txn_id"] == "T9"
    assert [c["case_id"] for c in b.cases_for_request("REQ1")] == ["CASE000001"]
    with pytest.raises(BundleMissing, match="mule_sop.app.prepare"):
        load_bundle(tmp_path_factory.mktemp("empty"))


def test_section_runs_to_the_next_heading() -> None:
    assert section(CLAIMS, "Claims we can make") == "## Claims we can make\n\n- Capture 80%."
    assert section(CLAIMS, "Nope") is None


def test_source_guard_allows_only_report_files_under_outputs(out: Path) -> None:
    assert safe_source(out, "sensitivity/report.md").name == "report.md"
    for bad in ("../secret.txt", "sensitivity/missing.md", "/etc/hosts"):
        with pytest.raises(PermissionError):
            safe_source(out, bad)


def test_evidence_is_verbatim_or_says_what_is_missing(out: Path) -> None:
    blocks = evidence(out)
    assert len(blocks) == len(EVIDENCE)
    claims = next(b for b in blocks if b["title"] == "Claims we can make")
    assert "Capture 80%" in claims["body"] and claims["missing"] is None
    gnn = next(b for b in blocks if b["file"] == "detection/gnn_confirm.md")
    assert gnn["body"] is None and "not found" in gnn["missing"]


def test_str_files_and_totals(out: Path) -> None:
    files = str_files(out, "CASE000001")
    assert files is not None and files["referral_md"] == "# Referral"
    assert str_files(out, "CASE000999") is None
    t = totals(LATE_OK["ours"] + LATE_OK["naive"])
    assert t == {"accounts": 3.0, "innocent_accounts": 3.0, "innocent_flagged": 1.0,
                 "innocent_inr": 23.0, "total_inr": 23.0}  # fmt: skip


def test_demo_picks_by_rule(out: Path) -> None:
    picks = demo_picks([CASE], REQUESTS, out / "str")
    assert picks["case_id"] == "CASE000001"  # police flow, new account, referred, STR on file
    assert picks["late_request_id"] == "REQ1"  # REQ2 holds an unflagged innocent account


def run_page(name: str) -> None:
    from mule_sop.app import views

    views.banner()
    getattr(views, name)()


PAGES = ["demo_page", "queue_page", "detail_page", "timeline_page", "police_page",
         "reports_page", "policy_page", "evidence_page"]  # fmt: skip


@pytest.mark.parametrize("name", PAGES)
def test_every_page_renders_with_the_banner(
    name: str, out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=(name,), default_timeout=30).run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(BANNER in m.value for m in at.markdown)


@pytest.mark.parametrize("step", range(9))
def test_every_demo_step_renders(step: int, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("demo_page",), default_timeout=30)
    at.session_state["demo_step"] = step
    at.run()
    assert not at.exception, [e.value for e in at.exception]
