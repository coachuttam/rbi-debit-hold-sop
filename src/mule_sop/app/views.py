"""Pages of the offline demo app (ADR-047). Every page reads the precomputed bundle only."""

from __future__ import annotations

import html
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import pandas as pd
import streamlit as st

from mule_sop.app.data import (
    BANNER,
    DEMO_PHONE,
    EXTERNAL_SCORE,
    EXTERNAL_SLOT,
    LIVE_LLM_WARNING,
    NOT_CONNECTED,
    Bundle,
    BundleMissing,
    Display,
    audit_file,
    check_reason,
    cite_html,
    deadline_basis,
    deadline_status,
    drafted_label,
    evidence,
    fact_texts,
    grievance_mis,
    late_headline,
    load_bundle,
    ollama_reachable,
    renders_as_markdown,
    resolve_output_dir,
    safe_source,
    split_referral,
    str_cases,
    str_files,
    tidy_citations,
    totals,
)
from mule_sop.app.graph import flow_figure
from mule_sop.config import Settings, load_yaml
from mule_sop.tracing.hold import inr
from mule_sop.workflow.records import export_record

try:  # aml-pipeline's widgets via _compat (ADR-001); plain Streamlit if it isn't linked
    from mule_sop._compat.ui import badge, kpi_card

    REUSED = True
except ImportError:  # pragma: no cover - depends on the local link
    REUSED = False  # hosted copies: plain widgets; a log line only, never shown to users
    logging.getLogger(__name__).info("aml-pipeline widgets not linked: plain widgets shown")

REVIEW, OK, BAD = "rgba(210,153,34,0.30)", "rgba(46,160,67,0.25)", "rgba(214,39,40,0.25)"
TABLE_ROWS, TABLE_HEIGHT = 12, 460  # longer tables scroll inside a box of this height
LAYOUT_CSS = """<style>
.sop-card{border:1px solid rgba(128,128,128,0.25);border-radius:10px;padding:12px 14px;
  margin-bottom:8px;overflow-wrap:break-word}
.sop-cards{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}
.sop-cards .sop-card{flex:1 1 10rem;margin-bottom:0}
.sop-card-label{font-size:0.78rem;opacity:0.7}
.sop-card-value{font-size:1.45rem;font-weight:650;line-height:1.25}
.sop-card-sub{font-size:0.8rem;opacity:0.8}
.sop-table{width:100%;border-collapse:collapse;font-size:0.875rem;margin-bottom:8px}
.sop-table-wrap{overflow-x:auto}
.sop-table th,.sop-table td{border-bottom:1px solid rgba(128,128,128,0.2);padding:6px 8px;
  text-align:left;vertical-align:top;overflow-wrap:break-word}
.sop-table th{font-weight:600;opacity:0.8}
</style>"""


# -- shared ---------------------------------------------------------------------------------
@st.cache_resource
def policy() -> Any:
    """The active policy file (every regulatory value shown in the app comes from it)."""
    from mule_sop.workflow.policy import load_policy

    return load_policy(Settings().policy_file)


# Relative to the repo root (main.py chdirs there, as for configs/): with a non-editable install
# (hosting), this module lives in site-packages, far from the repo.
DEMO_DATA = Path("demo_data")


def out_dir() -> Path:
    """outputs/ when it holds a full bundle, else the committed demo bundle (demo_data/)."""
    return resolve_output_dir(Path(Settings().output_dir), DEMO_DATA)


@st.cache_data(ttl=30, show_spinner=False)
def ollama_up() -> bool:
    return ollama_reachable(Settings().ollama_host)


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
    st.markdown(LAYOUT_CSS, unsafe_allow_html=True)


def d() -> Display:
    """Display-only neutral account ids (ACC-nnnn) for every page."""
    return get_bundle().display


def card(label: str, value: str, sub: str = "") -> None:
    """Label, big value and context line; text wraps instead of being cut with an ellipsis."""
    value, sub = d().text(value), d().text(sub)
    if REUSED:
        kpi_card(label, value, sub)
    else:  # the same card as aml-pipeline's, escaped (st.metric cuts long values)
        st.markdown(
            f'<div class="sop-card"><div class="sop-card-label">{html.escape(label)}</div>'
            f'<div class="sop-card-value">{html.escape(value)}</div>'
            f'<div class="sop-card-sub">{html.escape(sub)}</div></div>',
            unsafe_allow_html=True,
        )


def card_row(cards: list[tuple[str, str, str]]) -> None:
    """Cards in a row that wraps onto a new line when narrow (no cut or squeezed text)."""
    body = "".join(
        f'<div class="sop-card"><div class="sop-card-label">{html.escape(label)}</div>'
        f'<div class="sop-card-value">{html.escape(d().text(value))}</div>'
        f'<div class="sop-card-sub">{html.escape(d().text(sub))}</div></div>'
        for label, value, sub in cards
    )
    st.markdown(f'<div class="sop-cards">{body}</div>', unsafe_allow_html=True)


def pill(text: str, colour: str) -> str:
    if REUSED:
        return str(badge(text, colour))
    return f"`{text}`"


def cell(v: Any) -> Any:
    if isinstance(v, bool):
        return "✓" if v else "—"
    if isinstance(v, float):
        return "—" if pd.isna(v) else f"{v:,.2f}"
    return d().text(v)


def table_html(frame: pd.DataFrame) -> str:
    """An HTML table, every cell escaped (inert: untrusted text never renders as Markdown or
    HTML), and one line so Markdown passes it through as a single HTML block."""

    def esc(v: Any) -> str:  # <wbr>: ids may break after _ or - (copied text is unchanged)
        text = html.escape(str(v)).replace("\n", "<br>")
        return text.replace("_", "_<wbr>").replace("-", "-<wbr>")

    head = "".join(f"<th>{esc(c)}</th>" for c in frame.columns)
    body = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row) + "</tr>"
                   for row in frame.itertuples(index=False))  # fmt: skip
    return (
        f'<div class="sop-table-wrap"><table class="sop-table"><thead><tr>{head}</tr>'
        f"</thead><tbody>{body}</tbody></table></div>"
    )


def table(frame: pd.DataFrame) -> None:
    """A table whose cells wrap: nothing is cut at any width. Long tables scroll inside a box.

    (st.dataframe draws on a canvas and clips cells that don't fit; st.table renders cells as
    Markdown.)"""
    frame = frame.copy()
    for col in frame.columns:  # text columns may be object or pandas' string dtype
        frame[col] = frame[col].map(cell)
    box = st.container(height=TABLE_HEIGHT) if len(frame) > TABLE_ROWS else st.container()
    with box:
        st.markdown(table_html(frame), unsafe_allow_html=True)


def md(text: str, **kwargs: Any) -> None:
    st.markdown(d().text(text), **kwargs)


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


def pick_case(b: Bundle, label: str = "Case") -> dict[str, Any]:
    ids = [c["case_id"] for c in b.cases]
    current = st.session_state.get("case_id") or b.meta["demo"].get("case_id") or ids[0]
    chosen = st.selectbox(label, ids, index=ids.index(current) if current in ids else 0)
    st.session_state["case_id"] = chosen
    return b.case(chosen)


def detection_score(case: dict[str, Any]) -> str:
    """The fused detection model's score: bank-flow cases only (police cases start from a
    complaint and carry a trace confidence instead)."""
    return f"{case['score']:.2f}" if case["flow"] == "bank" and case["score"] is not None else "—"


def external_score(case: dict[str, Any]) -> str:
    """Always 'not connected': the slot exists, but no external score is supplied."""
    return NOT_CONNECTED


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


def show_graph(view: dict[str, Any], which: str, key: str, accounts: tuple[str, ...] = ()) -> None:
    fig = flow_figure(view, which, d(), accounts)
    st.plotly_chart(fig, key=key, config={"displayModeBar": False})


# -- maker-checker sandbox ------------------------------------------------------------------
def decide(case: dict[str, Any], checker: str, level: str, action: str) -> tuple[bool, str]:
    """One decision on a throwaway engine copy; the engine enforces R2/R3 (ADR-039)."""
    from mule_sop.workflow.audit import AuditStore
    from mule_sop.workflow.calendar import ManualClock
    from mule_sop.workflow.engine import SopEngine, SopError
    from mule_sop.workflow.policy import load_policy

    policy = load_policy(Settings().policy_file)
    staff = load_yaml(Path("configs/workflow_sim.yaml"))["staff"]
    src = case["sources"][0]
    source_id = src.get("request_id") or src.get("alert_id")
    start = datetime.fromisoformat(case["times"].get("hold") or str(get_bundle().meta["start"]))
    e = SopEngine(policy, ManualClock(start), AuditStore(), lambda a, t: float(src["amount"]))
    c = e.flag(case["account_id"], case["flow"], source_id, "system", {})
    e.propose(c.case_id, staff["maker"], float(src["amount"]), source_id, src["reasons"])
    try:
        if action == "reject":
            e.reject(c.case_id, source_id, checker, "rejected in the demo")
            return True, f"Rejected by {checker}; state {e.case(c.case_id).state}."
        placed = e.approve(c.case_id, source_id, checker, level)
        return True, (f"Approved by {checker} ({level}): {inr(placed)} held; "
                      f"state {e.case(c.case_id).state}.")  # fmt: skip
    except SopError as err:
        return False, f"Refused by the SOP engine: {err}"


def show_outcome(ok: bool, message: str) -> None:
    (st.success if ok else st.error)(message)


def approval_sandbox(case: dict[str, Any], key: str) -> None:
    """Approve/reject interactively on a throwaway engine copy."""
    from mule_sop.workflow.policy import load_policy

    policy = load_policy(Settings().policy_file)
    staff = load_yaml(Path("configs/workflow_sim.yaml"))["staff"]
    if not case["sources"]:
        st.info("No proposal recorded for this case.")
        return
    src = case["sources"][0]
    source_id = src.get("request_id") or src.get("alert_id")
    flagged = any("likely innocent" in r.lower() for r in src["reasons"])
    md(f"Proposal **{inr(src['amount'])}** on `{case['account_id']}` from `{source_id}`, "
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
        show_outcome(*decide(case, str(checker), str(level), str(action)))
    st.caption("Sandbox: a fresh engine copy of this proposal. The precomputed case is unchanged.")


# -- pages ------------------------------------------------------------------------------------
def queue_page() -> None:
    b = get_bundle()
    st.header("Case queue")
    if sub := b.meta.get("subset"):  # the committed demo bundle keeps a sample of the cases
        st.caption(
            f"Demo bundle: {sub['cases']} of {sub['of_cases']} simulated cases (every "
            "case with a draft, the demo cases and a sample of each outcome)."
        )
    now = as_of()
    flow = st.radio("Flow", ["all", "bank", "police"], horizontal=True, key="queue-flow")
    rows = []
    cases = [c for c in b.cases if flow == "all" or c["flow"] == flow]
    for c in sorted(cases, key=lambda c: (c["flow"] != "bank", -(c["score"] or 0))):
        src = c["sources"][0] if c["sources"] else {}
        innocent = any(
            "likely innocent" in r.lower() for s in c["sources"] for r in s.get("reasons", [])
        )
        rows.append({
            "case": c["case_id"], "flow": c["flow"], "state": c["state"],
            "detection score": detection_score(c),
            "external score": external_score(c),
            "top reason": (src.get("reasons") or ["—"])[0],
            "age (days)": c["account_age_days"],
            "suggested hold": inr(sum(s.get("amount", 0.0) for s in c["sources"])),
            "next deadline": next_deadline(c, now),
            "likely innocent": innocent,
        })  # fmt: skip
    if not rows:
        st.info("No cases in this flow.")
        return
    frame = pd.DataFrame(rows)
    notes = [f"{len(rows)} cases, bank flow first · clocks as of {now:%d %b %Y} (sidebar)."]
    notes.append("Detection score = the fused detection model's score (bank flow); police "
                 "cases start from a complaint and have none (their trace confidence is on "
                 f"Case detail). External score: {NOT_CONNECTED}, {EXTERNAL_SLOT}. Top "
                 "reason: the first one; all reasons on Case detail.")  # fmt: skip
    st.caption(" ".join(notes))
    table(frame)


def detail_page() -> None:
    b = get_bundle()
    st.header("Case detail")
    c = pick_case(b)
    st.markdown(" ".join([pill(c["flow"], OK), pill(c["state"], REVIEW)]), unsafe_allow_html=True)
    cols = st.columns(4)
    with cols[0]:
        if c["flow"] == "bank":
            card("Detection score", detection_score(c), "fused detection model")
        else:
            card("Detection score", "—",
                 f"police complaint; trace confidence {(c['score'] or 0):.2f}")  # fmt: skip
    with cols[1]:
        card(EXTERNAL_SCORE, external_score(c), EXTERNAL_SLOT)
    with cols[2]:
        card("Account age", f"{c['account_age_days']} days", c["account_id"])
    with cols[3]:
        placed = sum(x["amount"] for x in c["lines"])
        card("Held", inr(placed), f"{len(c['lines'])} complaint line(s)")
    st.subheader("Reasons")
    for s in c["sources"]:
        for r in s.get("reasons", []):
            md(f"- {r}")
    st.subheader("Profile check")
    bank = [s for s in c["sources"] if s.get("kind") == "bank"]
    profile = [r for s in bank for r in s["reasons"][1:]]
    md(profile[0] if profile else
             "No profile sentence: this case came from a police request (profile checks run on "
             "detection alerts).")  # fmt: skip
    police = [s for s in c["sources"] if s.get("kind") == "police"]
    if police:
        st.subheader("Trace graph")
        view = b.request(police[0]["request_id"])["receipt"]
        show_graph(view, "ours", key="detail-graph", accounts=(c["account_id"],))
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
    from mule_sop.reporting.notices import render_notice, render_reminder

    b = get_bundle()
    st.header("Case timeline")
    c = pick_case(b)
    now = as_of()
    ok = audit_ok(str(audit_file(out_dir(), b.meta)))
    st.markdown(pill("audit chain verified" if ok else "audit chain FAILED", OK if ok else BAD),
                unsafe_allow_html=True)  # fmt: skip
    st.subheader(f"SOP clocks as of {now:%d %b %Y}")
    table(pd.DataFrame([{"deadline": k, "due": when(v), "status": deadline_status(c, k, v, now),
                         "basis": deadline_basis(k, c, policy())}
                        for k, v in sorted(c["deadlines"].items(), key=lambda kv: kv[1] or "")
                        if v]))  # fmt: skip
    st.subheader("Steps")
    up_to_now(pd.DataFrame([{"when": when(h["at"]), "at": h["at"], "from": h["from"],
                             "to": h["to"]} for h in c["history"]]), now, "steps")  # fmt: skip
    st.subheader("Notice and reminders")
    bank = demo_bank()
    due = datetime.fromisoformat(c["deadlines"].get("explanation") or c["times"].get("hold")
                                 or str(b.meta["start"]))  # fmt: skip
    channel: Literal["sms", "letter"] = "sms" if c["digital_contact"] else "letter"
    with st.expander(f"Notice ({channel}) sent {when(c['times'].get('notice'))}", expanded=True):
        n = render_notice(channel, bank, c["case_id"], d().acc(c["account_id"]),
                          sum(x["amount"] for x in c["lines"]),
                          ["activity linked to a reported fraud"], due,
                          decision_days=policy().timers.decision_days)  # fmt: skip
        notice_card(n.body, channel)
    for r in c["reminders"]:
        with st.expander(f"Reminder, window day {r['day']}, sent {when(r['at'])}"):
            reminder = render_reminder(channel, bank, c["case_id"], d().acc(c["account_id"]), due)
            notice_card(reminder.body, channel)
    st.subheader("Escalations and release-risk alerts")
    up_to_now(pd.DataFrame([{"raised": when(a["at"]), "at": a["at"], "alert": a["name"],
                             "acted": when(c["acted"].get(a["name"]))} for a in c["alerts"]]),
              now, "alerts")  # fmt: skip
    events = audit_events(str(audit_file(out_dir(), b.meta)), c["case_id"], full=True)
    st.subheader("Customer notices")
    notices = [e for e in events if e["action"] == "CUSTOMER_NOTICE"]
    up_to_now(pd.DataFrame([{"when": when(e["ts"]), "at": e["ts"],
                             "notice": e["payload"]["kind"], "clause": e["payload"]["clause"],
                             "detail": e["payload"]["detail"]} for e in notices]),
              now, "customer notices")  # fmt: skip
    record = export_record(c, events, policy().records.retention_years)
    st.download_button("Export hold record (50(1A), JSON)",
                       d().text(json.dumps(record, indent=1, default=str)),
                       file_name=f"{c['case_id']}_hold_record.json",
                       mime="application/json")  # fmt: skip
    st.subheader("Audit events")
    rows = [{"when": when(e["ts"]), "at": e["ts"], "actor": e["actor"], "action": e["action"]}
            for e in events]  # fmt: skip
    up_to_now(pd.DataFrame(rows), now, "audit events")


def up_to_now(frame: pd.DataFrame, now: datetime, what: str) -> None:
    """Rows up to the as-of moment; later ones are hidden and counted."""
    if frame.empty:
        st.caption(f"No {what}.")
        return
    at = pd.to_datetime(frame["at"], format="ISO8601")  # whole and fractional seconds mix
    shown = frame[at <= pd.Timestamp(now)].drop(columns="at")
    hidden = len(frame) - len(shown)
    table(shown if len(shown) else pd.DataFrame({"when": [f"nothing yet on {now:%d %b %Y}"]}))
    if hidden:
        st.caption(f"{hidden} later {what} hidden: move the day slider to see them.")


@st.cache_resource
def audit_ok(path: str) -> bool:
    from mule_sop.workflow.audit import AuditStore

    return Path(path).exists() and AuditStore(path).verify()


@st.cache_data
def audit_events(path: str, case_id: str, full: bool = False) -> list[dict[str, Any]]:
    from mule_sop.workflow.audit import AuditStore

    if not Path(path).exists():
        return []
    keep = ("ts", "actor", "action", "payload") if full else ("ts", "actor", "action")
    return [{k: e.get(k) for k in keep} for e in AuditStore(path).events(case_id)]


def demo_bank() -> Any:
    """The bank config with an obviously fake phone number in place of its placeholder."""
    from mule_sop.reporting.notices import load_bank

    bank = load_bank()
    officer = bank.nodal_officer.model_copy(update={"phone": DEMO_PHONE})
    return bank.model_copy(update={"nodal_officer": officer})


def notice_card(body: str, channel: str) -> None:
    """A notice as the customer sees it: an SMS bubble, or a letter."""
    import html as _html

    text = _html.escape(d().text(body)).replace("\n", "<br>")
    if channel == "sms":
        style = ("max-width:420px;background:#e9f5e9;border:1px solid #b5d8b5;color:#111;"
                 "border-radius:18px 18px 18px 4px;padding:12px 14px;font-size:0.92rem;"
                 "line-height:1.35;box-shadow:0 1px 2px rgba(0,0,0,0.12);")  # fmt: skip
        head = '<div style="font-size:0.75rem;opacity:0.65;margin-bottom:4px;">SMS · SIM Bank</div>'
    else:
        style = ("max-width:620px;background:#fff;color:#111;border:1px solid #ccc;"
                 "padding:18px 22px;font-family:Georgia,serif;font-size:0.92rem;")  # fmt: skip
        head = '<div style="font-size:0.75rem;opacity:0.65;margin-bottom:6px;">Letter</div>'
    st.markdown(f'<div style="{style}">{head}{text}</div>', unsafe_allow_html=True)


def comparison(b: Bundle, request_id: str, moment: str, key: str) -> None:
    """Ours vs naive for one police request, side by side, with a generated headline. Ours
    sends likely-innocent proposals to review (not held); naive has no review step."""
    view = b.request(request_id)[moment]
    reported = float(b.request(request_id)["reported_amount"]) or 1.0
    ours, naive = totals(view["ours"], review_step=True), totals(view["naive"], review_step=False)
    days = int(b.meta["demo"]["late_days"]) if moment == "late" else 0
    if moment == "late":
        st.markdown(f"#### {late_headline(ours, naive, days)}")
    st.caption(f"Traced at {when(view['until'])}. Innocent = not a mule in the simulation's "
               "truth (known only because the data is synthetic).")  # fmt: skip
    extra = f"; {inr(ours['innocent_held_inr'])} held" if ours["innocent_held_inr"] else ""
    ours_cards = [
        ("Innocent accounts", f"{ours['innocent_accounts']:.0f}",
         f"{ours['innocent_flagged']:.0f} sent to review, {ours['innocent_held']:.0f} held"),
        ("Innocent ₹ sent to review", inr(ours["innocent_review_inr"]), "not held" + extra),
        ("Total held vs reported", ratio(ours["held_inr"], reported),
         f"{inr(ours['held_inr'])} held of {inr(reported)} reported; "
         f"{inr(ours['review_inr'])} more sent to review"),
    ]  # fmt: skip
    naive_cards = [
        ("Innocent accounts", f"{naive['innocent_accounts']:.0f}",
         f"{naive['innocent_accounts']:.0f} frozen — no review step"),
        ("Innocent ₹ frozen", inr(naive["innocent_inr"]),
         f"of {inr(naive['total_inr'])} on {naive['accounts']:.0f} accounts"),
        ("Total held vs reported", ratio(naive["held_inr"], reported),
         f"{inr(naive['held_inr'])} held of {inr(reported)} reported, on "
         f"{naive['accounts']:.0f} accounts"),
    ]  # fmt: skip
    cols = st.columns(2)  # headline numbers side by side; the cards wrap, never squeeze
    with cols[0]:
        st.subheader("Ours: proportional")
        card_row(ours_cards)
    with cols[1]:
        st.subheader("Naive: full amount wherever reached")
        card_row(naive_cards)
    st.markdown("**Ours: proportional, account by account**")  # full width: cells fit
    trace_table(view["ours"], review_step=True)
    st.markdown("**Naive: full amount wherever reached, account by account**")
    trace_table(view["naive"], review_step=False)
    for which, title in (("ours", "Ours: proportional"), ("naive", "Naive tracing")):
        st.markdown(f"**{title}: where the money went and what is held**")
        show_graph(view, which, key=f"{key}-{which}")


def ratio(held: float, reported: float) -> str:
    """Held as a multiple of the reported amount: 0.97×, 25.4×."""
    r = held / reported
    return f"{r:.2f}×" if r < 10 else f"{r:.1f}×"


def trace_table(holds: list[dict[str, Any]], review_step: bool) -> None:
    """Innocent and review rows first, then by amount."""
    rows = sorted(holds, key=lambda h: (not h["innocent"],
                                        not (review_step and h["likely_innocent"]),
                                        -h["amount"]))  # fmt: skip
    frame = pd.DataFrame([{
        "account": h["account_id"], "amount": inr(h["amount"]),
        "outcome": "sent to review (not held)" if review_step and h["likely_innocent"] else "held",
        "innocent (truth)": h["innocent"],
    } for h in rows])  # fmt: skip
    table(frame if len(frame) else pd.DataFrame({"account": ["none"]}))


def police_page() -> None:
    b = get_bundle()
    st.header("Police request: our trace vs naive")
    ids = [r["request_id"] for r in b.requests]
    demo = b.meta["demo"].get("late_request_id")
    rid = st.selectbox("Request", ids, index=ids.index(demo) if demo in ids else 0)
    r = b.request(rid)
    md(f"Reported {inr(r['reported_amount'])}; victim paid {when(r['txn_ts'])}; request "
             f"received {when(r['received_ts'])}.")  # fmt: skip
    late = f"Late: day {b.meta['demo']['late_days']} after the victim's payment"
    moment = st.radio(
        "Trace time", ["At receipt", late], horizontal=True, index=1 if rid == demo else 0
    )  # the Demo 9 view by default
    comparison(b, rid, "receipt" if moment == "At receipt" else "late", key="police")


def reports_page() -> None:
    b = get_bundle()
    st.header("Reports: referral package and STR draft")
    ids = str_cases(out_dir())
    if not ids:
        st.warning(
            f"No pre-generated drafts in {out_dir().name}/str " "(run scripts/run_str_eval.sh)."
        )
        return
    demo = b.meta["demo"].get("case_id")
    cid = st.selectbox("Referred case", ids, index=ids.index(demo) if demo in ids else 0)
    show_str(cid)


def show_str(cid: str) -> None:
    files = str_files(out_dir(), cid)
    if files is None:
        st.warning(f"No pre-generated draft for {cid}.")
        return
    dr = files["draft"]
    facts = {k: d().text(v) for k, v in fact_texts(dr["facts_section"]).items()}
    drafted = files["package"].get("generated_at")
    with st.expander("Referral package", expanded=False):
        before, explanation, after = split_referral(drafted_label(files["referral_md"]))
        md(before)
        if explanation is not None:
            st.text(d().text(explanation))  # the customer's own words: plain text, never Markdown
        md(after)
    st.subheader("Hybrid STR draft (pre-generated)")
    if drafted:
        st.markdown(pill(f"drafted at referral {when(drafted)[:11]}", OK), unsafe_allow_html=True)
    st.caption(f"Model `{dr['model']}` · source {dr['source']} · {dr['seconds']:.0f} s to draft. "
               "Facts section: template, every fact cited. Grounds: LLM, each sentence "
               "checked. Hover a citation to see its fact.")  # fmt: skip
    with st.expander("Facts section (template)"):
        for f in dr["facts_section"]:
            md(f"- {f}")
    st.markdown("**Grounds of suspicion**")
    for chk in dr["checks"]:
        sentence = cite_html(tidy_citations(d().text(chk["sentence"])), facts)
        if chk["problems"]:
            why = d().text("; ".join(check_reason(x) for x in chk["problems"]))
            st.markdown(f'<div style="background:{REVIEW};padding:6px 10px;border-radius:6px;'
                        f'margin:4px 0;">{sentence}<br><small><b>CHECK:</b> {why}</small></div>',
                        unsafe_allow_html=True)  # fmt: skip
        else:
            st.markdown(f'<div style="padding:2px 10px;">• {sentence}</div>',
                        unsafe_allow_html=True)  # fmt: skip
    if dr["check_note_violations"]:
        st.error(d().text("aml-pipeline check_note: "
                          + "; ".join(map(str, dr["check_note_violations"]))))  # fmt: skip
    if not ollama_up():  # nothing to load the model with: hide the button
        st.caption(
            "Live drafting is off here (no local Ollama reachable); the draft above "
            "was pre-generated."
        )
        return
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
        dr = draft_str(ReferralPackage.model_validate(package), s,
                      ollama_chat_fn(s, Settings().ollama_host))  # fmt: skip
    st.write(f"Source: {dr.source} · {dr.seconds:.0f} s")
    for chk in dr.checks:  # LLM output: plain text, never Markdown or HTML
        st.text(f"{'[CHECK] ' if chk['problems'] else ''}{d().text(chk['sentence'])}")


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
    st.code(path.read_text(), language="yaml", wrap_lines=True)
    st.subheader("configs/tracing.yaml")
    st.code(Path("configs/tracing.yaml").read_text(), language="yaml", wrap_lines=True)


def evidence_page() -> None:
    st.header("Evidence")
    st.caption("Copied from saved report files and only formatted for display: no number on "
               "this page is typed by hand. Every block names its seed set and links to its "
               "source file.")  # fmt: skip
    blocks = evidence(out_dir())
    groups = list(dict.fromkeys(e["group"] for e in blocks))
    for gi, group in enumerate(groups):
        st.subheader(group)
        for e in [b for b in blocks if b["group"] == group]:
            source = (f"Source: [`{out_dir().name}/{e['file']}`](?view=source&file={e['file']}) · "
                      f"section '{e['heading']}'")  # fmt: skip
            if gi == 0:  # the claims, in plain words, first and open
                st.markdown(f"**{e['title']}**")
                body_or_missing(e)
                st.caption(source)
                continue
            with st.expander(e["title"]):
                body_or_missing(e)
                st.caption(source)


def body_or_missing(e: dict[str, Any]) -> None:
    if e["body"]:
        st.markdown(e["body"])
    else:
        st.warning(e["missing"])


def source_page(relative: str) -> None:
    st.header(f"Source: {out_dir().name}/{relative}")
    st.markdown("[← back](./evidence)")
    try:
        path = safe_source(out_dir(), relative)
    except PermissionError as err:
        st.error(str(err))
        return
    st.caption(f"Last written {datetime.fromtimestamp(path.stat().st_mtime):%d %b %Y %H:%M}")
    if renders_as_markdown(relative):
        md(path.read_text())
    else:  # packages, drafts and logs hold untrusted text: plain only
        st.code(d().text(path.read_text()), language=None, wrap_lines=True)


# -- demo mode --------------------------------------------------------------------------------
STEPS: list[tuple[str, int, str]] = [
    ("A new account", 25, "{age}"),
    ("A police complaint flags it", 25, "A victim reports to NCRP; the bank receives the "
     "request. The account is flagged and a case opens."),
    ("Trace the money", 40, "We follow the victim's money forward with the proportional rule; "
     "only money that is traceably the victim's is proposed for a hold."),
    ("Hold proposal", 30, "One proposal per account still holding traced money, with reasons "
     "and a likely-innocent flag."),
    ("Maker-checker approval", 30, "The analyst proposes; a checker of the right level approves. "
     "Try approving as the maker: the engine refuses."),
    ("Customer notice", 20, "The customer is told promptly, with reasons and how to explain."),
    ("SOP clocks", 30, "Every deadline is tracked: explanation, decision, referral, day "
     "{release_day} release."),
    ("Referral and STR draft", 40, "Unexplained cases are referred to the Jurisdictional "
     "Police Authority; the STR draft is ready, with "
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
    say = say.replace("{release_day}", str(policy().timers.police_window_days + 1))  # R10
    c = b.case(pick["case_id"])
    st.session_state["case_id"] = c["case_id"]
    police = next(s for s in c["sources"] if s.get("kind") == "police")
    request = b.request(police["request_id"])
    if step == 0:
        say = (f"A {c['account_age_days']}-day-old account receives money from a reported "
               "fraud. Nothing else is known about it yet.")  # fmt: skip
    st.header(f"Demo {step + 1}/{len(STEPS)}: {title}")
    st.progress((step + 1) / len(STEPS), text=f"~{seconds} s on this step · {total // 60} min "
                f"{total % 60} s in all")  # fmt: skip
    st.info(say)
    if step == 0:
        cols = st.columns(3)
        with cols[0]:
            card("Account", c["account_id"], "synthetic")
        with cols[1]:
            card("Account age", f"{c['account_age_days']} days", "when the money arrived")
        with cols[2]:
            card("Case", c["case_id"], "opened by the police complaint")
    elif step == 1:
        md(f"Request `{request['request_id']}`: reported {inr(request['reported_amount'])}, "
           f"victim paid {when(request['txn_ts'])}, "
           f"received {when(request['received_ts'])}.")  # fmt: skip
        table(pd.DataFrame([{"when": when(h["at"]), "from": h["from"], "to": h["to"]}
                            for h in c["history"][:2]]))  # fmt: skip
    elif step == 2:
        hops = pick.get("case_hops") or 1
        if pick.get("moved_2_3_hops"):
            st.caption(f"Before the request arrived, the money moved {hops} hops to this account.")
        else:
            st.caption("Money still in the first account, so the hold is placed here.")
        show_graph(request["receipt"], "ours", key="demo-graph", accounts=(c["account_id"],))
    elif step == 3:
        for r in police["reasons"]:
            md(f"- {r}")
        table(pd.DataFrame([{"account": h["account_id"], "hold": inr(h["amount"]),
                             "hops": len(h["trace_path"]), "confidence": h["confidence"],
                             "likely innocent": h["likely_innocent"]}
                            for h in request["receipt"]["ours"]]))  # fmt: skip
    elif step == 4:
        staff = load_yaml(Path("configs/workflow_sim.yaml"))["staff"]
        st.markdown(f"**1. The maker (`{staff['maker']}`) tries to approve their own proposal:**")
        show_outcome(*decide(c, staff["maker"], staff["checker_level"], "approve"))
        st.markdown(f"**2. A senior officer (`{staff['checker']}`) approves:**")
        show_outcome(*decide(c, staff["checker"], staff["checker_level"], "approve"))
        with st.expander("Try it yourself (sandbox)"):
            approval_sandbox(c, key="demo")
    elif step in (5, 6):
        timeline_brief(c, notice=step == 5)
    elif step == 7:
        show_str(c["case_id"])
    else:
        comparison(b, pick["late_request_id"], "late", key="demo-late")
    nav = st.container(horizontal=True)  # buttons as wide as their labels, never cut
    if nav.button("◀ Back", disabled=step == 0, width="content"):
        st.session_state["demo_step"] = step - 1
        st.rerun()
    if nav.button("Next ▶", disabled=step == len(STEPS) - 1, width="content"):
        st.session_state["demo_step"] = step + 1
        st.rerun()


def timeline_brief(c: dict[str, Any], notice: bool) -> None:
    from mule_sop.reporting.notices import render_notice

    if notice:
        due = datetime.fromisoformat(c["deadlines"].get("explanation") or c["times"]["hold"])
        channel: Literal["sms", "letter"] = "sms" if c["digital_contact"] else "letter"
        n = render_notice(channel, demo_bank(), c["case_id"], d().acc(c["account_id"]),
                          sum(x["amount"] for x in c["lines"]),
                          ["activity linked to a reported fraud"], due,
                          decision_days=policy().timers.decision_days)  # fmt: skip
        notice_card(n.body, channel)
        return
    now = as_of()
    st.caption(f"Status as of {now:%d %b %Y} (sidebar day slider).")
    table(pd.DataFrame([{"deadline": k, "due": when(v), "status": deadline_status(c, k, v, now),
                         "basis": deadline_basis(k, c, policy())}
                        for k, v in sorted(c["deadlines"].items(), key=lambda kv: kv[1] or "")
                        if v]))  # fmt: skip
    table(pd.DataFrame([{"when": when(h["at"]), "from": h["from"], "to": h["to"]}
                        for h in c["history"]]))  # fmt: skip


def complaints_page() -> None:
    """Complaints MIS (68(9)): acknowledged on receipt, resolved within the policy window."""
    b = get_bundle()
    st.header("Complaints (MIS)")
    if not b.grievances:
        st.info("No complaints in this bundle (rebuild it with `python -m mule_sop.app.prepare`).")
        return
    m = grievance_mis(b.grievances)
    days = policy().grievance.resolution_days
    cols = st.columns(4)
    with cols[0]:
        card("Complaints filed", f"{m['filed']}", "seed 42, 90-day simulation")
    with cols[1]:
        card("Acknowledged on receipt", f"{m['acknowledged_on_receipt']}", "68(9)")
    with cols[2]:
        card(f"Resolved within {days} days", f"{m['resolved_in_time']}",
             f"{m['missed']} missed · {m['open']} open")  # fmt: skip
    with cols[3]:
        med = m["median_days_to_resolve"]
        card("Median days to resolve", "—" if med is None else f"{med:.1f}", "received → resolved")
    table(pd.DataFrame([{"complaint": g["grievance_id"], "case": g["case_id"],
                         "received": when(g["received"]), "acknowledged": when(g["acknowledged"]),
                         "due": when(g["due"]), "resolved": when(g.get("resolved")),
                         "missed": bool(g["missed"])} for g in b.grievances]))  # fmt: skip
