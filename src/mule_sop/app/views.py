"""Pages of the offline demo app (ADR-047). Every page reads the precomputed bundle only."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from mule_sop.app.data import (
    BANNER,
    EXTERNAL_SCORE,
    LIVE_LLM_WARNING,
    Bundle,
    BundleMissing,
    evidence,
    load_bundle,
    safe_source,
    str_cases,
    str_files,
    totals,
)
from mule_sop.config import Settings, load_yaml
from mule_sop.tracing.hold import inr

try:  # aml-pipeline's widgets via _compat (ADR-001); plain Streamlit if it isn't linked
    from mule_sop._compat.ui import CITATIONS, Edge, badge, build_figure, kpi_card, show_table

    REUSED = True
except ImportError:  # pragma: no cover - depends on the local link
    REUSED = False

REVIEW, OK, BAD = "rgba(210,153,34,0.30)", "rgba(46,160,67,0.25)", "rgba(214,39,40,0.25)"


# -- shared ---------------------------------------------------------------------------------
def out_dir() -> Path:
    return Path(Settings().output_dir)


@st.cache_resource(show_spinner="Loading the demo bundle…")
def bundle() -> Bundle:
    return load_bundle(out_dir())


def get_bundle() -> Bundle:
    try:
        return bundle()
    except BundleMissing as err:
        st.error(str(err))
        st.stop()
        raise


def banner() -> None:
    st.markdown(
        '<div style="background:rgba(214,39,40,0.12);border:1px solid rgba(214,39,40,0.4);'
        'border-radius:8px;padding:6px 12px;margin-bottom:8px;font-weight:600;">'
        f"{BANNER}</div>",
        unsafe_allow_html=True,
    )


def card(label: str, value: str, sub: str = "") -> None:
    if REUSED:
        kpi_card(label, value, sub)
    else:
        st.metric(label, value, help=sub or None)


def pill(text: str, colour: str) -> str:
    if REUSED:
        return str(badge(text, colour))
    return f"`{text}`"


def table(frame: pd.DataFrame) -> None:
    if REUSED:
        show_table(frame)
    else:
        st.dataframe(frame, hide_index=True)


def when(value: str | None) -> str:
    return "—" if not value else pd.Timestamp(value).strftime("%d %b %Y %H:%M")


def as_of() -> datetime:
    """The sidebar's 'as of' day: SOP clocks and countdowns are shown at this moment."""
    b = get_bundle()
    start = datetime.fromisoformat(str(b.meta["start"]))
    day = st.session_state.get("as_of_day", 10)
    return start + timedelta(days=int(day))


def sidebar(b: Bundle) -> None:
    with st.sidebar:
        st.caption(f"Seed {b.meta['seed']} · bundle built {b.meta['generated']}")
        st.slider("SOP clock: day of the simulation", 0, int(b.meta["horizon_days"]),
                  key="as_of_day", value=st.session_state.get("as_of_day", 10))  # fmt: skip
        if not REUSED:
            st.caption("aml-pipeline widgets not linked: plain widgets shown.")


def pick_case(b: Bundle, label: str = "Case") -> dict[str, Any]:
    ids = [c["case_id"] for c in b.cases]
    current = st.session_state.get("case_id") or b.meta["demo"].get("case_id") or ids[0]
    chosen = st.selectbox(label, ids, index=ids.index(current) if current in ids else 0)
    st.session_state["case_id"] = chosen
    return b.case(chosen)


def external_score(case: dict[str, Any]) -> str:
    return f"{case['score']:.2f}" if case["flow"] == "bank" and case["score"] is not None else "—"


def next_deadline(case: dict[str, Any], now: datetime) -> str:
    closed = case["times"].get("closed")
    if closed and pd.Timestamp(closed) <= pd.Timestamp(now):
        return "closed"
    due = sorted(
        (pd.Timestamp(v), k) for k, v in case["deadlines"].items()
        if v and pd.Timestamp(v) >= pd.Timestamp(now)
    )  # fmt: skip
    if not due:
        return "—"
    left = due[0][0] - pd.Timestamp(now)
    return f"{due[0][1]} in {left.days} d {left.seconds // 3600} h"


# -- trace graph ----------------------------------------------------------------------------
def trace_figure(view: dict[str, Any], which: str, key_accounts: list[str]) -> Any:
    """Victim credit (red), our traced path (orange), naive reach (grey)."""
    victim = view["victim_edge"]
    ours = {(e["src"], e["dst"]) for e in view["ours_edges"]}
    pairs: dict[tuple[str, str], str] = {(victim["src"], victim["dst"]): "victim"}
    for a, b in ours:
        pairs.setdefault((a, b), "ours")
    if which == "naive":
        for e in view["naive_edges"]:
            pairs.setdefault(
                (e["src"], e["dst"]), "ours" if (e["src"], e["dst"]) in ours else "naive"
            )
    if not REUSED:
        return None
    edges = [
        Edge(a, b, i, kind == "victim", kind == "ours", f"{a} → {b} ({kind})")
        for i, ((a, b), kind) in enumerate(pairs.items())
    ]
    fig = build_figure(edges, CITATIONS, key_accounts)
    fig.update_layout(height=380)
    return fig


def show_graph(view: dict[str, Any], which: str, key_accounts: list[str], key: str) -> None:
    fig = trace_figure(view, which, key_accounts)
    if fig is None:
        st.caption("Graph needs aml-pipeline's ui_graph (not linked).")
        return
    st.plotly_chart(fig, key=key)
    st.caption("Red: victim's credit · orange: our proportional trace · grey: reached only by "
               "naive tracing. Labels: accounts held.")  # fmt: skip


# -- maker-checker sandbox ------------------------------------------------------------------
def approval_sandbox(case: dict[str, Any], key: str) -> None:
    """Approve/reject on a throwaway engine copy; the engine enforces R2/R3 (ADR-039)."""
    from mule_sop.workflow.audit import AuditStore
    from mule_sop.workflow.calendar import ManualClock
    from mule_sop.workflow.engine import SopEngine, SopError
    from mule_sop.workflow.policy import load_policy

    policy = load_policy(Settings().policy_file)
    staff = load_yaml(Path("configs/workflow_sim.yaml"))["staff"]
    sources = case["sources"]
    if not sources:
        st.info("No proposal recorded for this case.")
        return
    src = sources[0]
    source_id = src.get("request_id") or src.get("alert_id")
    flagged = any("likely innocent" in r.lower() or "review" in r.lower() for r in src["reasons"])
    st.markdown(f"Proposal **{inr(src['amount'])}** on `{case['account_id']}` from `{source_id}`, "
                f"maker `{staff['maker']}`." + (" " + pill("likely innocent: review", REVIEW)
                if flagged else ""), unsafe_allow_html=True)  # fmt: skip
    cols = st.columns(3)
    checker = cols[0].selectbox("Checker", [staff["maker"], staff["checker"], staff["second"]],
                                index=1, key=f"{key}-who")  # fmt: skip
    level = cols[1].selectbox("Checker's level", policy.approval.levels,
                              index=policy.approval.levels.index(staff["checker_level"]),
                              key=f"{key}-level")  # fmt: skip
    action = cols[2].radio("Decision", ["approve", "reject"], key=f"{key}-act", horizontal=True)
    if st.button("Submit decision (sandbox)", key=f"{key}-go"):
        start = datetime.fromisoformat(case["times"].get("hold") or str(get_bundle().meta["start"]))
        e = SopEngine(policy, ManualClock(start), AuditStore(), lambda a, t: float(src["amount"]))
        c = e.flag(case["account_id"], case["flow"], source_id, "system", {})
        e.propose(c.case_id, staff["maker"], float(src["amount"]), source_id, src["reasons"])
        try:
            if action == "reject":
                e.reject(c.case_id, source_id, checker, "rejected in the demo")
                st.success(f"Rejected by {checker}; state {e.case(c.case_id).state}.")
            else:
                placed = e.approve(c.case_id, source_id, checker, level)
                st.success(f"Approved by {checker} ({level}): {inr(placed)} held; "
                           f"state {e.case(c.case_id).state}.")  # fmt: skip
        except SopError as err:
            st.error(f"Refused by the SOP engine: {err}")
    st.caption("Sandbox: a fresh engine copy of this proposal. The precomputed case is unchanged.")


# -- pages ------------------------------------------------------------------------------------
def queue_page() -> None:
    b = get_bundle()
    st.header("Case queue")
    now = as_of()
    rows = []
    for c in sorted(b.cases, key=lambda c: -(c["score"] or 0)):
        src = c["sources"][0] if c["sources"] else {}
        innocent = any(
            "likely innocent" in r.lower() for s in c["sources"] for r in s.get("reasons", [])
        )
        rows.append({
            "case": c["case_id"], "flow": c["flow"], "state": c["state"],
            "intake score": round(c["score"] or 0.0, 2), EXTERNAL_SCORE: external_score(c),
            "top reason": (src.get("reasons") or ["—"])[0][:90],
            "account age (days)": c["account_age_days"],
            "suggested hold": inr(sum(s.get("amount", 0.0) for s in c["sources"])),
            "next deadline": next_deadline(c, now),
            "likely innocent": "review" if innocent else "",
        })  # fmt: skip
    st.caption(f"{len(rows)} cases · clocks as of {now:%d %b %Y} (sidebar). Intake score = "
               "trace confidence (police) or the detection score (bank).")  # fmt: skip
    table(pd.DataFrame(rows))


def detail_page() -> None:
    b = get_bundle()
    st.header("Case detail")
    c = pick_case(b)
    st.markdown(" ".join([pill(c["flow"], OK), pill(c["state"], REVIEW)]), unsafe_allow_html=True)
    cols = st.columns(4)
    with cols[0]:
        card("Intake score", f"{(c['score'] or 0):.2f}", "trace confidence or detection score")
    with cols[1]:
        card(EXTERNAL_SCORE, external_score(c), "bank flow only; simulated")
    with cols[2]:
        card("Account age", f"{c['account_age_days']} days", c["account_id"])
    with cols[3]:
        placed = sum(x["amount"] for x in c["lines"])
        card("Held", inr(placed), f"{len(c['lines'])} complaint line(s)")
    st.subheader("Reasons")
    for s in c["sources"]:
        for r in s.get("reasons", []):
            st.markdown(f"- {r}")
    st.subheader("Profile check")
    bank = [s for s in c["sources"] if s.get("kind") == "bank"]
    profile = [r for s in bank for r in s["reasons"][1:]]
    st.write(profile[0] if profile else
             "No profile sentence: this case came from a police request (profile checks run on "
             "detection alerts).")  # fmt: skip
    police = [s for s in c["sources"] if s.get("kind") == "police"]
    if police:
        st.subheader("Trace graph")
        view = b.request(police[0]["request_id"])["receipt"]
        show_graph(view, "ours", [c["account_id"]], key="detail-graph")
    st.subheader("Hold proposal per complaint")
    lines = {x["source_id"]: x for x in c["lines"]}
    table(pd.DataFrame([{
        "source": s.get("request_id") or s.get("alert_id"), "proposed": inr(s.get("amount", 0)),
        "confidence": s.get("confidence"), "trace path": " → ".join(s.get("trace_path", [])),
        "placed": inr(lines[k]["amount"]) if (k := s.get("request_id") or s.get("alert_id"))
        in lines else "not placed", "line status": lines.get(k, {}).get("status", "—"),
    } for s in c["sources"]]))  # fmt: skip
    st.subheader("Approve / reject (maker-checker)")
    approval_sandbox(c, key="detail")


def timeline_page() -> None:
    from mule_sop.reporting.notices import load_bank, render_notice, render_reminder

    b = get_bundle()
    st.header("Case timeline")
    c = pick_case(b)
    now = as_of()
    ok = audit_ok(str(b.meta["audit_path"]))
    st.markdown(pill("audit chain verified" if ok else "audit chain FAILED", OK if ok else BAD),
                unsafe_allow_html=True)  # fmt: skip
    st.subheader(f"SOP clocks as of {now:%d %b %Y}")
    rows = []
    for k, v in sorted(c["deadlines"].items(), key=lambda kv: kv[1] or ""):
        left = pd.Timestamp(v) - pd.Timestamp(now) if v else pd.Timedelta(0)
        status = "due" if left.total_seconds() > 0 else "passed"
        status = "missed" if k in c["missed"] else status
        countdown = f"{left.days} d {left.seconds // 3600} h" if status == "due" else ""
        rows.append({"deadline": k, "due": when(v), "status": status, "countdown": countdown})
    table(pd.DataFrame(rows))
    st.subheader("Steps")
    table(pd.DataFrame([{"when": when(h["at"]), "from": h["from"], "to": h["to"]}
                        for h in c["history"]]))  # fmt: skip
    st.subheader("Notice and reminders")
    bank = load_bank()
    due = datetime.fromisoformat(c["deadlines"].get("explanation") or c["times"].get("hold")
                                 or str(b.meta["start"]))  # fmt: skip
    channel = "sms" if c["digital_contact"] else "letter"
    with st.expander(f"Notice ({channel}) sent {when(c['times'].get('notice'))}", expanded=True):
        n = render_notice(channel, bank, c["case_id"], c["account_id"],  # type: ignore[arg-type]
                          sum(x["amount"] for x in c["lines"]),
                          ["activity linked to a reported fraud"], due)  # fmt: skip
        st.text(n.body)
    for r in c["reminders"]:
        with st.expander(f"Reminder, window day {r['day']}, sent {when(r['at'])}"):
            st.text(render_reminder(channel, bank, c["case_id"], c["account_id"], due).body)  # type: ignore[arg-type]
    st.subheader("Escalations and release-risk alerts")
    table(pd.DataFrame([{"alert": a["name"], "raised": when(a["at"]),
                         "acted": when(c["acted"].get(a["name"]))} for a in c["alerts"]])
          if c["alerts"] else pd.DataFrame({"alert": ["none"]}))  # fmt: skip
    st.subheader("Audit events")
    table(pd.DataFrame(audit_events(str(b.meta["audit_path"]), c["case_id"])))


@st.cache_resource
def audit_ok(path: str) -> bool:
    from mule_sop.workflow.audit import AuditStore

    return Path(path).exists() and AuditStore(path).verify()


@st.cache_data
def audit_events(path: str, case_id: str) -> list[dict[str, Any]]:
    from mule_sop.workflow.audit import AuditStore

    if not Path(path).exists():
        return []
    keep = ("ts", "actor", "action")
    return [{k: e.get(k) for k in keep} for e in AuditStore(path).events(case_id)]


def comparison(b: Bundle, request_id: str, moment: str, key: str) -> None:
    """Ours vs naive for one police request, side by side."""
    view = b.request(request_id)[moment]
    st.caption(f"Traced at {when(view['until'])}. Innocent = not a mule in the simulation's "
               "truth (known only because the data is synthetic).")  # fmt: skip
    cols = st.columns(2)
    sides = [(cols[0], "ours", "Ours: proportional"),
             (cols[1], "naive", "Naive: full amount wherever reached")]  # fmt: skip
    for col, which, title in sides:
        holds = view[which]
        t = totals(holds)
        with col:
            st.subheader(title)
            a, b2 = st.columns(2)
            with a:
                card("Innocent accounts", f"{t['innocent_accounts']:.0f}",
                     f"{t['innocent_flagged']:.0f} flagged for review before any hold")  # fmt: skip
            with b2:
                card("Innocent ₹ frozen", inr(t["innocent_inr"]),
                     f"of {inr(t['total_inr'])} on {t['accounts']:.0f} accounts")  # fmt: skip
            show_graph(view, which, [h["account_id"] for h in holds], key=f"{key}-{which}")
            frame = pd.DataFrame([{"account": h["account_id"], "hold": inr(h["amount"]),
                                   "innocent (truth)": h["innocent"],
                                   "likely-innocent flag": h["likely_innocent"]}
                                  for h in holds])  # fmt: skip
            table(frame if len(frame) else pd.DataFrame({"account": ["none"]}))


def police_page() -> None:
    b = get_bundle()
    st.header("Police request: our trace vs naive")
    ids = [r["request_id"] for r in b.requests]
    demo = b.meta["demo"].get("late_request_id")
    rid = st.selectbox("Request", ids, index=ids.index(demo) if demo in ids else 0)
    r = b.request(rid)
    st.write(f"Reported {inr(r['reported_amount'])}; victim paid {when(r['txn_ts'])}; request "
             f"received {when(r['received_ts'])}.")  # fmt: skip
    late = f"Late: day {b.meta['demo']['late_days']} after the victim's payment"
    moment = st.radio("Trace time", ["At receipt", late], horizontal=True)
    comparison(b, rid, "receipt" if moment == "At receipt" else "late", key="police")


def reports_page() -> None:
    b = get_bundle()
    st.header("Reports: referral package and STR draft")
    ids = str_cases(out_dir())
    if not ids:
        st.warning("No pre-generated drafts in outputs/str (run scripts/run_str_eval.sh).")
        return
    demo = b.meta["demo"].get("case_id")
    cid = st.selectbox("Referred case", ids, index=ids.index(demo) if demo in ids else 0)
    show_str(cid)


def show_str(cid: str) -> None:
    files = str_files(out_dir(), cid)
    if files is None:
        st.warning(f"No pre-generated draft for {cid}.")
        return
    d = files["draft"]
    with st.expander("Referral package", expanded=False):
        st.markdown(files["referral_md"])
    st.subheader("Hybrid STR draft (pre-generated)")
    st.caption(f"Model `{d['model']}` · source {d['source']} · {d['seconds']:.0f} s to draft. "
               "Facts section: template, every fact cited. Grounds: LLM, each sentence "
               "checked.")  # fmt: skip
    with st.expander("Facts section (template)"):
        for f in d["facts_section"]:
            st.markdown(f"- {f}")
    st.markdown("**Grounds of suspicion**")
    for chk in d["checks"]:
        if chk["problems"]:
            st.markdown(f'<div style="background:{REVIEW};padding:4px 8px;border-radius:6px;">'
                        f"{chk['sentence']}<br><small><b>CHECK:</b> {'; '.join(chk['problems'])}"
                        "</small></div>", unsafe_allow_html=True)  # fmt: skip
        else:
            st.markdown(f"- {chk['sentence']}")
    if d["check_note_violations"]:
        st.error("aml-pipeline check_note: " + "; ".join(map(str, d["check_note_violations"])))
    with st.expander("Generate live (optional)"):
        st.warning(LIVE_LLM_WARNING)
        sure = st.checkbox("I have closed other apps; load the model", key=f"live-{cid}")
        if st.button("Generate live", disabled=not sure, key=f"go-{cid}"):
            live_draft(files["package"])


def live_draft(package: dict[str, Any]) -> None:
    from mule_sop.reporting.referral import ReferralPackage
    from mule_sop.reporting.str_draft import draft_str, load_str_settings, ollama_chat_fn

    s = load_str_settings()
    with st.spinner("Drafting with the local model…"):
        d = draft_str(ReferralPackage.model_validate(package), s,
                      ollama_chat_fn(s, Settings().ollama_host))  # fmt: skip
    st.write(f"Source: {d.source} · {d.seconds:.0f} s")
    for chk in d.checks:
        st.markdown(f"- {'**[CHECK]** ' if chk['problems'] else ''}{chk['sentence']}")


def policy_page() -> None:
    from mule_sop.tracing.hold import load_tracing_params

    st.header("Policy (read-only)")
    p = load_tracing_params()
    st.markdown(f"Tracing rule in force: **{p.rule}**. Supported bank-policy options: "
                f"{', '.join(f'`{r}`' for r in p.rules)}. LIFO holds fewer innocent accounts "
                "at slightly lower capture (ADR-046); set `rule:` in "
                "`configs/tracing.yaml`.")  # fmt: skip
    path = Settings().policy_file
    st.subheader(str(path))
    st.code(path.read_text(), language="yaml")
    st.subheader("configs/tracing.yaml")
    st.code(Path("configs/tracing.yaml").read_text(), language="yaml")


def evidence_page() -> None:
    st.header("Evidence")
    st.caption("Every block is copied verbatim from a saved report file; no number on this "
               "page is typed by hand. Follow 'source' to see the whole file.")  # fmt: skip
    for e in evidence(out_dir()):
        st.subheader(e["title"])
        if e["body"]:
            st.markdown(e["body"].split("\n", 1)[1] if e["body"].startswith("## ") else e["body"])
        else:
            st.warning(e["missing"])
        st.markdown(f"Source: [`outputs/{e['file']}`](?view=source&file={e['file']}) · "
                    f"section '{e['heading']}'")  # fmt: skip
        st.divider()


def source_page(relative: str) -> None:
    st.header(f"Source: outputs/{relative}")
    st.markdown("[← back](./evidence)")
    try:
        path = safe_source(out_dir(), relative)
    except PermissionError as err:
        st.error(str(err))
        return
    st.caption(f"Last written {datetime.fromtimestamp(path.stat().st_mtime):%d %b %Y %H:%M}")
    st.markdown(path.read_text())


# -- demo mode --------------------------------------------------------------------------------
STEPS: list[tuple[str, int, str]] = [
    ("A new account", 25, "A mule account opened a few weeks ago. Nothing is known yet."),
    ("A police complaint flags it", 25, "A victim reports to NCRP; the bank receives the "
     "request. The account is flagged and a case opens."),
    ("Trace the money", 40, "We follow the victim's money forward with the proportional rule; "
     "only money that is traceably the victim's is proposed for a hold."),
    ("Hold proposal", 30, "One proposal per account still holding traced money, with reasons "
     "and a likely-innocent flag."),
    ("Maker-checker approval", 30, "The analyst proposes; a checker of the right level approves. "
     "Try approving as the maker: the engine refuses."),
    ("Customer notice", 20, "The customer is told promptly, with reasons and how to explain."),
    ("SOP clocks", 30, "Every deadline is tracked: explanation, decision, referral, day 31."),
    ("Referral and STR draft", 40, "Unexplained cases are referred; the STR draft is ready, with "
     "every LLM sentence checked and flagged ones highlighted."),
    ("A late police request", 60, "Seven days late, money has spread. Naive tracing freezes "
     "innocent merchants; ours flags the few innocent accounts for review instead."),
]  # fmt: skip


def demo_page() -> None:
    b = get_bundle()
    pick = b.meta["demo"]
    if not pick.get("case_id") or not pick.get("late_request_id"):
        st.error("The bundle has no demo picks; rerun `python -m mule_sop.app.prepare`.")
        return
    step = int(st.session_state.get("demo_step", 0))
    total = sum(s[1] for s in STEPS)
    title, seconds, say = STEPS[step]
    st.header(f"Demo {step + 1}/{len(STEPS)}: {title}")
    st.progress((step + 1) / len(STEPS), text=f"~{seconds} s on this step · {total // 60} min "
                f"{total % 60} s in all")  # fmt: skip
    st.info(say)
    c = b.case(pick["case_id"])
    st.session_state["case_id"] = c["case_id"]
    police = next(s for s in c["sources"] if s.get("kind") == "police")
    request = b.request(police["request_id"])
    if step == 0:
        cols = st.columns(3)
        with cols[0]:
            card("Account", c["account_id"], "synthetic")
        with cols[1]:
            card("Account age at hold", f"{c['account_age_days']} days", "new account")
        with cols[2]:
            card("Case", c["case_id"], f"flow: {c['flow']}")
    elif step == 1:
        st.write(f"Request `{request['request_id']}`: reported "
                 f"{inr(request['reported_amount'])}, victim paid {when(request['txn_ts'])}, "
                 f"received {when(request['received_ts'])}.")  # fmt: skip
        table(pd.DataFrame([{"when": when(h["at"]), "from": h["from"], "to": h["to"]}
                            for h in c["history"][:2]]))  # fmt: skip
    elif step == 2:
        show_graph(request["receipt"], "ours", [c["account_id"]], key="demo-graph")
    elif step == 3:
        for r in police["reasons"]:
            st.markdown(f"- {r}")
        table(pd.DataFrame([{"account": h["account_id"], "hold": inr(h["amount"]),
                             "confidence": h["confidence"], "likely innocent": h["likely_innocent"]}
                            for h in request["receipt"]["ours"]]))  # fmt: skip
    elif step == 4:
        approval_sandbox(c, key="demo")
    elif step in (5, 6):
        timeline_brief(c, notice=step == 5)
    elif step == 7:
        show_str(c["case_id"])
    else:
        comparison(b, pick["late_request_id"], "late", key="demo-late")
    nav = st.columns([1, 1, 6])
    if nav[0].button("◀ Back", disabled=step == 0):
        st.session_state["demo_step"] = step - 1
        st.rerun()
    if nav[1].button("Next ▶", disabled=step == len(STEPS) - 1):
        st.session_state["demo_step"] = step + 1
        st.rerun()


def timeline_brief(c: dict[str, Any], notice: bool) -> None:
    from mule_sop.reporting.notices import load_bank, render_notice

    if notice:
        due = datetime.fromisoformat(c["deadlines"].get("explanation") or c["times"]["hold"])
        channel = "sms" if c["digital_contact"] else "letter"
        n = render_notice(channel, load_bank(), c["case_id"], c["account_id"],  # type: ignore[arg-type]
                          sum(x["amount"] for x in c["lines"]),
                          ["activity linked to a reported fraud"], due)  # fmt: skip
        st.text(n.body)
        return
    table(pd.DataFrame([{"deadline": k, "due": when(v), "missed": k in c["missed"]}
                        for k, v in c["deadlines"].items()]))  # fmt: skip
    table(pd.DataFrame([{"when": when(h["at"]), "from": h["from"], "to": h["to"]}
                        for h in c["history"]]))  # fmt: skip
