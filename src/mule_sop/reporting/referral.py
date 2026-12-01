"""Police referral package (G): structured JSON + Markdown, no LLM (R6, R7, R8).

The schema is this prototype's own (`mule-sop-referral/0.1`), labelled as such: it is
not an official NCRP-CFCFRMS or FIU-IND format, and no official field names are used.
Built from the SOP case, its sources (police complaints with trace paths, or detection
alerts), the simulated transactions and the append-only audit log.
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any

import pandas as pd
from pydantic import BaseModel, Field

from mule_sop.workflow.engine import HoldLine, SopCase

SCHEMA = "mule-sop-referral/0.1"
SCHEMA_NOTE = (
    "Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or "
    "FIU-IND format. Synthetic data only."
)
MAX_TXNS = 20
COMPLAINT_KEYS = (
    "request_id",
    "victim_acct",
    "first_mule_acct",
    "txn_id",
    "reported_amount",
    "txn_ts",
    "received_ts",
)

EXPLANATIONS = {  # synthetic customer explanations by reply type (Step 7 samples)
    "genuine": "These credits are from my relatives for a family function. I can share "
    "the invitation and their bank statements.",
    "partial": "Some friends sent me money and I passed it on as they asked. I do not "
    "remember who they were.",
}


MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|~])")


def plain_md(text: str) -> str:
    """Untrusted text (customer's words, LLM output) made inert in Markdown: HTML and every
    Markdown control character escaped, so no link, image or tag can render."""
    return MD_SPECIAL.sub(r"\\\1", html.escape(text, quote=False)).replace("\n", " ")


class Txn(BaseModel):
    txn_id: str
    ts: str
    from_acct: str
    to_acct: str
    amount: float
    channel: str


class ReferralPackage(BaseModel):
    """One case, ready for the Jurisdictional Police Authority (definition (viiia))."""

    schema_id: str = Field(default=SCHEMA)
    schema_note: str = Field(default=SCHEMA_NOTE)
    case_id: str
    account_id: str
    flow: str
    state: str
    generated_at: str
    account: dict[str, Any]
    complaints: list[dict[str, str]]
    alerts: list[dict[str, Any]]
    reasons: list[str]
    trace_paths: list[dict[str, Any]]
    transactions: list[Txn]
    hold_ledger: list[dict[str, Any]]
    timeline: list[dict[str, Any]]
    deadlines: dict[str, str]
    customer_explanation: dict[str, Any] | None
    referred_to: str = ""  # definition (viiia): routed station via NCRP-CFCFRMS, else branch's
    edd_satisfactory: bool | None
    missed_deadlines: list[str]


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]


def _txn(row: dict[str, Any]) -> Txn:
    return Txn(
        txn_id=str(row["txn_id"]),
        ts=pd.Timestamp(str(row["ts"])).isoformat(),
        from_acct=str(row["from_acct"]),
        to_acct=str(row["to_acct"]),
        amount=round(float(row["amount"]), 2),
        channel=str(row["channel"]),
    )


def _path_transactions(
    txns: pd.DataFrame, request: dict[str, Any], path: list[str]
) -> list[dict[str, Any]]:
    """The victim credit, then transfers between consecutive path accounts until receipt."""
    start = pd.Timestamp(str(request["txn_ts"]))
    end = pd.Timestamp(str(request["received_ts"]))
    rows = _records(txns[txns["txn_id"] == request["txn_id"]])
    window = txns[(txns["ts"] >= start) & (txns["ts"] <= end)]
    for a, b in zip(path, path[1:], strict=False):
        rows += _records(window[(window["from_acct"] == a) & (window["to_acct"] == b)])
    return rows


def _alert_transactions(
    txns: pd.DataFrame, account: str, day: pd.Timestamp
) -> list[dict[str, Any]]:
    """Credits to the account in the 3 days before the alert, largest first."""
    recent = txns[(txns["to_acct"] == account) & (txns["ts"] < day)]
    recent = recent[recent["ts"] >= day - pd.Timedelta(days=3)]
    return _records(recent.nlargest(MAX_TXNS, "amount"))


def _line(x: HoldLine) -> dict[str, Any]:
    return {
        "source_id": x.source_id,
        "amount": x.amount,
        "placed_at": x.placed_at.isoformat(),
        "status": x.status,
        "closed_at": x.closed_at.isoformat() if x.closed_at else None,
    }


def _explanation(case: SopCase, response: str | None, text: str | None) -> dict[str, Any] | None:
    if not response or response == "none" or "explanation" not in case.times:
        return None
    kind = response.split(":")[0]
    return {
        "received_at": case.times["explanation"].isoformat(),
        "quality_recorded_by_bank": kind,
        "text": text if text is not None else EXPLANATIONS.get(kind, ""),
    }


def build_referral(
    case: SopCase,
    sources: list[dict[str, Any]],
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    requests: pd.DataFrame,
    audit_events: list[dict[str, Any]],
    response: str | None,
    now: datetime,
    explanation_text: str | None = None,
) -> ReferralPackage:
    """Assemble the package from the case, its sources and the logs."""
    acct = accounts[accounts["account_id"] == case.account_id].iloc[0]
    complaints: list[dict[str, str]] = []
    paths: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    reasons: list[str] = []
    rows: list[dict[str, Any]] = []
    for src in sources:
        reasons += [r for r in src.get("reasons", []) if r not in reasons]
        if src["kind"] == "police":
            req = _records(requests[requests["request_id"] == src["request_id"]])[0]
            complaints.append({k: str(req[k]) for k in COMPLAINT_KEYS})
            path = {k: src[k] for k in ("request_id", "trace_path", "confidence")}
            paths.append(path)
            rows += _path_transactions(txns, req, [str(req["victim_acct"]), *src["trace_path"]])
        else:
            alerts.append({k: src[k] for k in ("alert_id", "score", "alert_date")})
            day = pd.Timestamp(str(src["alert_date"]))
            rows += _alert_transactions(txns, case.account_id, day)
    unique = {str(r["txn_id"]): r for r in rows}
    ordered = sorted(unique.values(), key=lambda r: pd.Timestamp(str(r["ts"])))
    timeline = [{k: e[k] for k in ("ts", "actor", "action")} for e in audit_events]
    return ReferralPackage(
        case_id=case.case_id,
        account_id=case.account_id,
        flow=case.flow,
        state=str(case.state),
        generated_at=now.isoformat(),
        account={
            "open_date": str(pd.Timestamp(str(acct["open_date"])).date()),
            "occupation": str(acct["occupation"]),
            "declared_income": round(float(acct["declared_income"]), 2),
            "account_type": str(acct["account_type"]),
        },
        complaints=complaints,
        alerts=alerts,
        reasons=reasons,
        trace_paths=paths,
        transactions=[_txn(r) for r in ordered][:MAX_TXNS],
        hold_ledger=[_line(x) for x in case.lines],
        timeline=timeline,
        deadlines={k: v.isoformat() for k, v in case.deadlines.items()},
        customer_explanation=_explanation(case, response, explanation_text),
        edd_satisfactory=case.edd_satisfactory,
        missed_deadlines=list(case.missed),
        referred_to=referral_target(),
    )


def referral_target() -> str:
    """Who the case is reported to, from the policy file (R8, definition (viiia))."""
    from mule_sop.config import Settings
    from mule_sop.workflow.policy import load_policy

    r = load_policy(Settings().policy_file).referral
    return (f"{r.target}: the police station the complaint was routed to via NCRP-CFCFRMS "
            "(where it came that way), else the police station with jurisdiction over the "
            "servicing branch")  # fmt: skip


def to_markdown(pkg: ReferralPackage) -> str:
    """Readable package for the analyst and the police liaison."""
    a = pkg.account
    lines = [
        f"# Referral package {pkg.case_id}",
        "",
        f"> {pkg.schema_id}: {pkg.schema_note}",
        "",
        f"- Account: `{pkg.account_id}` ({a['occupation']}, opened {a['open_date']})",
        f"- Flow: {pkg.flow}; state: {pkg.state}; generated {pkg.generated_at}",
        f"- Referred to: {pkg.referred_to or referral_target()}",
        "",
        "## Reasons",
        *[f"- {r}" for r in pkg.reasons],
        "",
        "## Complaints, trace paths and alerts",
    ]
    for c in pkg.complaints:
        amount = float(c["reported_amount"])
        lines.append(
            f"- {c['request_id']}: victim `{c['victim_acct']}` reported ₹{amount:,.2f} "
            f"(txn {c['txn_id']}, {c['txn_ts']})"
        )
    for p in pkg.trace_paths:
        route = " -> ".join(p["trace_path"])
        lines.append(f"- Path for {p['request_id']}: {route} (confidence {p['confidence']:.2f})")
    lines += [
        f"- Alert {x['alert_id']}: score {x['score']:.2f} on {x['alert_date']}" for x in pkg.alerts
    ]
    lines += ["", "## Transactions", "| time | from | to | amount | channel | id |",
              "|---|---|---|---|---|---|"]  # fmt: skip
    for t in pkg.transactions:
        cells = [t.ts, t.from_acct, t.to_acct, f"₹{t.amount:,.2f}", t.channel, t.txn_id]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## Hold ledger"]
    for h in pkg.hold_ledger:
        lines.append(
            f"- {h['source_id']}: ₹{h['amount']:,.2f}, placed {h['placed_at']}, {h['status']}"
        )
    lines += ["", "## Deadlines", *[f"- {k}: {v}" for k, v in pkg.deadlines.items()], ""]
    lines.append("## Customer explanation (customer's own words, unverified)")
    explained = pkg.customer_explanation
    lines.append(f"> {plain_md(str(explained['text']))}" if explained else "None received in time.")
    lines += ["", "## Timeline (audit log)"]
    lines += [f"- {e['ts']} {e['actor']}: {e['action']}" for e in pkg.timeline]
    return "\n".join(lines) + "\n"
