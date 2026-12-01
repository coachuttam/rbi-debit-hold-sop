"""Demo app loaders and a smoke render of every page on a tiny fixture bundle (ADR-047)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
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
            "ours_edges": [{"src": "M1", "dst": "M2", "amount": 7.0}], "naive": naive,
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
    "history": [{"at": T, "from": "FLAGGED", "to": "PROPOSED"},
                {"at": "2022-10-30T01:02:03.456789", "from": "PROPOSED", "to": "HOLD_PLACED"}],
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
    claims = blocks[0]  # the claims come first, in their own group
    assert claims["group"] == "Claims we can make" and claims["title"].startswith("Claims")
    assert "Capture 80%" in claims["body"] and claims["missing"] is None
    assert all("seeds" in b["title"] for b in blocks)  # every heading names its seed set
    gnn = next(b for b in blocks if b["file"] == "detection/gnn_confirm.md")
    assert gnn["body"] is None and "not found" in gnn["missing"]


def test_str_files_and_totals(out: Path) -> None:
    files = str_files(out, "CASE000001")
    assert files is not None and files["referral_md"] == "# Referral"
    assert str_files(out, "CASE000999") is None
    ours = totals(LATE_OK["ours"])  # M2: innocent, flagged -> sent to review, not held
    assert ours["innocent_flagged"] == 1 and ours["innocent_held"] == 0
    assert ours["held_inr"] == 0 and ours["review_inr"] == 5.0
    naive = totals(LATE_OK["naive"], review_step=False)  # no review step: all held
    assert naive["innocent_flagged"] == 0 and naive["held_inr"] == 18.0


def test_demo_picks_by_rule(out: Path) -> None:
    picks = demo_picks([CASE], REQUESTS, out / "str")
    assert picks["case_id"] == "CASE000001"  # police flow, new account, referred, STR on file
    assert not picks["moved_2_3_hops"]  # hop 1 only: the demo says the money was still there
    assert picks["late_request_id"] == "REQ1"  # REQ2 holds an unflagged innocent account
    # a case whose money moved 2 hops and whose draft has one flagged sentence wins
    two = json.loads(json.dumps(CASE)) | {"case_id": "CASE000009", "account_id": "M9"}
    two["sources"][0]["trace_path"] = ["M1", "M9"]
    (out / "str" / "CASE000009_referral.json").write_text(
        json.dumps({"case_id": "CASE000009", "account_id": "M9"})
    )
    saved = json.loads((out / "str" / "checkpoints" / "CASE000001.json").read_text())
    (out / "str" / "checkpoints" / "CASE000009.json").write_text(json.dumps(saved))
    picks = demo_picks([CASE, two], REQUESTS, out / "str")
    assert picks["case_id"] == "CASE000009" and picks["moved_2_3_hops"]
    assert picks["flagged_sentences"] == 1


def shown_table(at: Any, i: int = 0) -> pd.DataFrame:
    """The i-th table the app rendered (escaped HTML from views.table), as a DataFrame."""
    import html
    import re

    tables = [m.value for m in at.markdown if '<table class="sop-table">' in m.value]
    rows = re.findall(r"<tr>(.*?)</tr>", tables[i])
    cells = [[html.unescape(c.replace("<wbr>", "")) for c in re.findall(r"<t[hd]>(.*?)</t[hd]>", r)]
             for r in rows]  # fmt: skip
    return pd.DataFrame(cells[1:], columns=cells[0])


def run_page(name: str) -> None:
    from mule_sop.app import views

    views.banner()
    getattr(views, name)()


PAGES = ["complaints_page",
         "demo_page", "queue_page", "detail_page", "timeline_page", "police_page",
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


def test_display_ids_hide_labels_but_keep_victims_and_shops() -> None:
    from mule_sop.app.data import Display
    from mule_sop.app.prepare import display_ids

    ids = display_ids(["SIM-MULE000001 SIM-BEN000002 SIM-LAYER000003 SIM-VIC000004",
                       "SIM-SHOP000005 SIM-REQ000006 SIM-TXN000007 SIM-CUS000008"])  # fmt: skip
    assert set(ids) == {"SIM-MULE000001", "SIM-BEN000002", "SIM-LAYER000003", "SIM-CUS000008"}
    assert sorted(ids.values()) == ["ACC-0001", "ACC-0002", "ACC-0003", "ACC-0004"]
    d = Display(ids)
    text = d.text("SIM-MULE000001 paid SIM-SHOP000005 (SIM-VIC000004, SIM-REQ000006)")
    assert "MULE" not in text and "SIM-SHOP000005" in text and "SIM-VIC000004" in text
    assert d.acc("SIM-BEN999999").startswith("ACC-x")  # not in the bundle: still neutral


def test_late_headline_is_generated_from_the_totals() -> None:
    from mule_sop.app.data import late_headline

    ours = totals([hold("M", 44_387.0, False, False), hold("S1", 300.0, True, True),
                   hold("S2", 377.0, True, True)])  # fmt: skip
    naive = totals([hold(f"S{i}", 45_531.0, True, False) for i in range(16)], review_step=False)
    text = late_headline(ours, naive, 7)
    assert text.startswith("7 days after the victim paid, naive tracing freezes ₹7.3L on 16")
    assert "no review step" in text
    assert "ours holds ₹44,387 and sends 2 innocent accounts (₹677) to review" in text
    assert "held" not in text.split("ours")[1].replace("ours holds", "")  # review is not held
    alone = totals([hold("M", 10.0, False, False)])
    assert late_headline(alone, naive, 7).endswith("ours holds ₹10 and no innocent account.")


def test_citations_show_their_fact_on_hover() -> None:
    from mule_sop.app.data import cite_html, fact_texts

    facts = fact_texts(["Account opened 2022-08-07. [F01]", "Victim paid ₹5 <x>. [F02]"])
    assert facts == {"F01": "Account opened 2022-08-07.", "F02": "Victim paid ₹5 <x>."}
    html = cite_html("It was paid [F02] & held [F09].", facts)
    assert 'title="Victim paid ₹5 &lt;x&gt;."' in html and "&amp; held" in html
    assert 'title="fact not found"' in html


def test_graph_labels_and_colours() -> None:
    from mule_sop.app.data import Display
    from mule_sop.app.graph import GREY, YELLOW, flow_figure

    big = view([hold("M2", 5.0, True, True)],
               [hold(f"SHOP{i}", 9.0, i < 2, True) for i in range(9)])  # fmt: skip
    big["naive_edges"] += [{"txn_id": f"T{i}", "src": "M1", "dst": f"SHOP{i}", "amount": 9.0,
                            "ts": T} for i in range(9)]  # fmt: skip
    for which in ("ours", "naive"):
        fig = flow_figure(big, which, Display())
        nodes = next(x for x in fig.data if x.mode == "markers+text")
        colour = dict(zip(nodes.hovertext, nodes.marker.color, strict=True))
        labels = [x for x in nodes.text if x]
        innocent = [k for k, c in colour.items() if c == YELLOW]
        assert innocent  # innocent accounts held are yellow in both graphs
        assert all("review" not in x for x in labels) or which == "ours"
        if which == "naive":  # 11 accounts: only victim, receiving mule and innocent labelled
            assert len(labels) == 4 and GREY not in [colour[k] for k in innocent]
    assert {t.name for t in fig.data if t.name} >= {"victim payment", "innocent account held"}


def test_notice_sentence_ends_before_the_explanation_request() -> None:
    from datetime import datetime

    from mule_sop.reporting.notices import load_bank, render_notice

    body = render_notice("sms", load_bank(), "C1", "ACC1", 10.0, ["linked to fraud."],
                         datetime(2022, 9, 9), decision_days=7).body  # fmt: skip
    assert "Reason: linked to fraud. Please explain" in body


def test_streamlit_toolbar_is_minimal() -> None:
    root = Path(__file__).resolve().parents[2]
    assert 'toolbarMode = "minimal"' in (root / ".streamlit/config.toml").read_text()


def test_demo_approval_step_shows_both_outcomes(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("demo_page",), default_timeout=30)
    at.session_state["demo_step"] = 4
    at.run()
    assert any("(R2)" in e.value for e in at.error)
    assert any(s.value.startswith("Approved by") for s in at.success)


def table_page() -> None:
    import pandas as pd

    from mule_sop.app import views

    frame = pd.DataFrame(
        {"account": pd.Series(["SIM-MULE000001 -> SIM-SHOP000002"], dtype="string")}
    )
    views.table(frame)


def test_tables_show_neutral_ids_for_string_dtype_columns(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    meta = json.loads((out / "app" / "meta.json").read_text())
    meta["display_ids"] = {"SIM-MULE000001": "ACC-0001"}
    (out / "app" / "meta.json").write_text(json.dumps(meta))
    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(table_page, default_timeout=30).run()
    assert shown_table(at).iloc[0, 0] == "ACC-0001 -> SIM-SHOP000002"


def test_deadline_status_met_missed_due_and_lapsed() -> None:
    from mule_sop.app.data import deadline_status

    c = json.loads(json.dumps(CASE))
    c["times"] |= {"explanation": "2022-09-05T10:00:00"}
    due = "2022-09-12T23:59:59"
    assert deadline_status(c, "decision", due, "2022-09-08") == "due in 4 d 23 h"
    assert deadline_status(c, "decision", due, "2022-09-11") == (
        "met (decided: continue and refer 10 Sep 2022)"  # referral after the explanation
    )
    assert deadline_status(c, "notice", "2022-09-02T14:00:00", "2022-09-03") == (
        "met (notice sent 02 Sep 2022)"
    )
    c["missed"] = ["decision"]
    assert deadline_status(c, "decision", due, "2022-09-20") == "missed"
    c2 = json.loads(json.dumps(CASE))
    assert deadline_status(c2, "explanation", "2022-09-09T23:59:59", "2022-09-10").startswith(
        "lapsed: no explanation"
    )


def test_pretty_formats_names_levels_and_rupees_but_keeps_numbers() -> None:
    from mule_sop.app.data import pretty, seed_set

    raw = ('| | {"genuine": 0.55, "partial": 0.25, "none": 0.2} | [2, 24] (base) |\n'
           "- main: innocent_inr_held default 1.7 vs naive 1,092,150.8: pass\n"
           "| naive_baseline | c_fused_rank_gnn | seeds [42, 43, 44, 45, 46] |")  # fmt: skip
    out = pretty(raw, "h")
    assert "genuine 55% · partial 25% · none 20%" in out and "2–24 h (base)" in out
    assert "per complaint: innocent ₹ held default ₹2 vs naive ₹10.9L: pass" in out
    assert "Naive tracing" in out and "Fused + GNN rank average" in out and "seeds 42–46" in out
    assert seed_set("One at a time, seeds [42, 43, 44]") == "seeds 42–44"
    assert seed_set("Fresh seeds 67-89 (23 seeds)") == "seeds 67–89"
    assert seed_set("no seeds here") == "seeds not stated"


def test_referral_state_line_reads_drafted_at_referral() -> None:
    from mule_sop.app.data import drafted_label

    line = "- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00"
    assert drafted_label(line) == "- Flow: police; drafted at referral 12 Sep 2022"


def test_legend_lists_only_what_is_drawn() -> None:
    from mule_sop.app.data import Display
    from mule_sop.app.graph import flow_figure

    names = {t.name for t in flow_figure(view([], []), "naive", Display()).data if t.name}
    assert names == {"victim payment", "not held"}  # nothing held: no orange or yellow entries


def queue_page_only() -> None:
    from mule_sop.app import views

    views.queue_page()


def test_queue_shows_detection_score_and_an_unconnected_external_slot(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views
    from mule_sop.app.data import EXTERNAL_SLOT, NOT_CONNECTED

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(queue_page_only, default_timeout=30).run()
    frame = shown_table(at)
    assert "intake score" not in frame.columns
    assert frame["detection score"].iloc[0] == "—"  # police flow: no detection score
    assert frame["external score"].iloc[0] == NOT_CONNECTED
    assert any(EXTERNAL_SLOT in c.value for c in at.caption)  # what the slot is, on screen
    assert frame["likely innocent"].iloc[0] in ("✓", "—")


def test_reports_page_shows_no_raw_account_ids(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import re

    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    ckpt = out / "str" / "checkpoints" / "CASE000001.json"
    saved = json.loads(ckpt.read_text())
    saved["draft"]["facts_section"] = ["Account SIM-BEN000051 opened 2022-08-10. [F01]"]
    saved["draft"]["checks"] = [{"sentence": "SIM-MULE000136 paid SIM-BEN000051 [F01, F02].",
                                 "problems": ["SIM-BEN000051 amount not in facts"],
                                 "cited": True}]  # fmt: skip
    saved["package"] = {"generated_at": "2022-09-12T00:00:00"}
    ckpt.write_text(json.dumps(saved))
    (out / "str" / "CASE000001_referral.md").write_text(
        "- Account: `SIM-BEN000051`\n- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00"
    )
    meta = json.loads((out / "app" / "meta.json").read_text())
    meta["display_ids"] = {"SIM-BEN000051": "ACC-0001", "SIM-MULE000136": "ACC-0002"}
    (out / "app" / "meta.json").write_text(json.dumps(meta))
    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("reports_page",), default_timeout=30).run()
    text = " ".join(m.value for m in at.markdown)
    assert not re.search(r"SIM-(MULE|BEN|LAYER)\d+", text)
    assert "ACC-0001" in text and "drafted at referral 12 Sep 2022" in text and "CHECK" in text


def test_notice_account_suffix_matches_the_display_id() -> None:
    from datetime import datetime

    from mule_sop.app.data import Display
    from mule_sop.reporting.notices import load_bank, render_notice

    shown = Display({"SIM-BEN000051": "ACC-0228"}).acc("SIM-BEN000051")
    body = render_notice(
        "sms", load_bank(), "C1", shown, 10.0, ["x"], datetime(2022, 9, 9), decision_days=7
    ).body
    assert f"a/c XX{shown[-4:]} " in body and shown[-4:] == "0228"


def test_str_text_tidying() -> None:
    from mule_sop.app.data import check_reason, tidy_citations

    assert tidy_citations("It involves a mule account [F03]. [F05]") == (
        "It involves a mule account [F03, F05]."
    )
    assert tidy_citations("Paid [F05, F04].") == "Paid [F05, F04]."
    assert (
        check_reason("amount 30000.0 not in cited facts") == "amount ₹30,000.00 not in cited facts"
    )


def test_edge_and_shop_labels() -> None:
    from mule_sop.app.data import Display
    from mule_sop.app.graph import edge_label

    assert edge_label(486.0, 16_197.66) == "₹486 traced (of ₹16,198 sent)"
    assert edge_label(8_684.0, 8_684.0) == "₹8,684"
    assert Display().short("SIM-SHOP000456") == "SHOP-0456"
    assert Display({"SIM-BEN000051": "ACC-0228"}).short("SIM-BEN000051") == "ACC-0228"


def test_ours_graph_never_calls_review_accounts_held() -> None:
    from mule_sop.app.data import Display
    from mule_sop.app.graph import flow_figure

    fig = flow_figure(LATE_OK, "ours", Display())
    nodes = next(x for x in fig.data if x.mode == "markers+text")
    review = [h for h in nodes.hovertext if h.startswith("M2")]
    assert review == ["M2: ₹5 to review (not held)"]
    assert "innocent: sent to review" in {x.name for x in fig.data if x.name}


def demo_step_page(step: int) -> None:
    import streamlit as st

    from mule_sop.app import views

    st.session_state["demo_step"] = step
    views.demo_page()


def test_demo_clocks_show_status_not_missed(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(demo_step_page, args=(6,), default_timeout=30).run()
    frame = shown_table(at)
    assert "status" in frame.columns and "missed" not in frame.columns


def test_queue_flow_filter_and_bank_first(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    bank = json.loads(json.dumps(CASE)) | {"case_id": "CASE000002", "flow": "bank", "score": 0.4}
    cases = json.loads((out / "app" / "cases.json").read_text()) + [bank]
    (out / "app" / "cases.json").write_text(json.dumps(cases))
    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(queue_page_only, default_timeout=30).run()
    assert list(shown_table(at)["flow"]) == ["bank", "police"]  # bank first
    at.radio(key="queue-flow").set_value("police").run()
    assert list(shown_table(at)["flow"]) == ["police"]


def test_complaints_mis_page_shows_the_68_9_counts(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    g = {"grievance_id": "G1", "case_id": "CASE000001", "received": T, "acknowledged": T,
         "due": "2022-10-02T10:00:00", "resolved": "2022-09-06T10:00:00",
         "missed": False}  # fmt: skip
    (out / "app" / "grievances.json").write_text(json.dumps([g]))
    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("complaints_page",), default_timeout=30).run()
    text = " ".join(m.value for m in at.markdown)
    assert not at.exception and "Acknowledged on receipt" in text and "68(9)" in text


def test_held_vs_reported_shows_the_exact_ratio(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import re

    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("police_page",), default_timeout=30).run()
    text = " ".join(m.value for m in at.markdown)
    ratios = re.findall(r">(\d+\.\d+)×<", text)  # the ratio is the big value (either card)
    assert ratios and all(len(r.split(".")[1]) == 2 for r in ratios)  # e.g. 0.97×, not 1.0×
    assert "held of ₹50,000 reported" in text  # the ₹ amounts move to the caption
    assert views.ratio(44_387, 45_531) == "0.97×" and views.ratio(1_160_000, 45_684) == "25.4×"


def test_users_never_see_the_widget_link_notice(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(out))
    monkeypatch.setattr(views, "REUSED", False)  # as on a hosted copy
    views.bundle.clear()
    at = AppTest.from_function(run_page, args=("demo_page",), default_timeout=30).run()
    shown = [e.value for e in (*at.caption, *at.markdown, *at.info, *at.warning)]
    assert not any("not linked" in str(v) for v in shown)
    assert any("sop-card" in str(v) for v in shown)  # wrapping cards, not st.metric


def test_external_field_is_never_the_fused_score(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The slot is not connected: no case, bank or police, shows a number there (the fused
    score is the detection score)."""
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views
    from mule_sop.app.data import NOT_CONNECTED

    bank = json.loads(json.dumps(CASE)) | {"case_id": "CASE000002", "flow": "bank", "score": 0.93}
    cases = json.loads((out / "app" / "cases.json").read_text()) + [bank]
    (out / "app" / "cases.json").write_text(json.dumps(cases))
    monkeypatch.setenv("OUTPUT_DIR", str(out))
    views.bundle.clear()
    for c in (CASE, bank):
        assert views.external_score(c) == NOT_CONNECTED != views.detection_score(c)
    frame = shown_table(AppTest.from_function(queue_page_only, default_timeout=30).run())
    assert set(frame["external score"]) == {NOT_CONNECTED}
    assert "0.93" in set(frame["detection score"])  # the fused score shows as detection score
    assert not (frame["external score"] == frame["detection score"]).any()
    at = AppTest.from_function(run_page, args=("detail_page",), default_timeout=30)
    at.session_state["case_id"] = "CASE000002"
    at.run()
    shown = " ".join(m.value for m in at.markdown)
    assert "0.93" in shown  # the bank case is on screen: its detection score is shown
    external = shown.split("External score", 1)[1].split("</div></div>", 1)[0]
    assert NOT_CONNECTED in external and "0.93" not in external
