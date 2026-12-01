"""Tracing evaluation against the simulator's taint ground truth (ADR-038).

Per police request, at its trace time (`received_ts`):

- tainted still in system: the complaint's own victim money still sitting in accounts;
- tainted held: sum over held accounts of min(hold, that account's true taint from the
  complaint);
- innocent ₹ held: hold beyond the account's true taint from **all** complaints (other
  victims' money frozen under a complaint is not innocent);
- innocent accounts held: held accounts not labelled mule (and how many were flagged
  likely innocent); accounts held.

`merge_holds` adds the merged view (ADR-046): complaints in receipt order, each account's
lines summed and capped at its balance (the SOP engine's ledger rule), scored per account.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd

from mule_sop.schemas import HoldProposal, Label


def taint_events(taint: pd.DataFrame, txns: pd.DataFrame) -> pd.DataFrame:
    """Taint rows with time and both accounts; the victim side of each origin is dropped."""
    j = taint.merge(txns[["txn_id", "ts", "from_acct", "to_acct"]], on="txn_id")
    inflow = j.assign(account=j["to_acct"], delta=j["amount"])
    onward = j[j["txn_id"] != j["source_txn"]]
    outflow = onward.assign(account=onward["from_acct"], delta=-onward["amount"])
    cols = ["ts", "source_txn", "account", "delta"]
    return pd.concat([inflow[cols], outflow[cols]], ignore_index=True)


def true_taint(events: pd.DataFrame, until: pd.Timestamp, source: str | None = None) -> pd.Series:
    """Tainted money per account at `until` (one complaint's source, or all)."""
    e = events[events["ts"] <= until]
    if source is not None:
        e = e[e["source_txn"] == source]
    held: pd.Series = e.groupby("account")["delta"].sum().clip(lower=0.0)
    return held[held > 0.005]


DEEP_ROLES = ("merchant", "shop")  # planted genuine endpoints of layering (ADR-035)


def score_holds(
    holds: list[HoldProposal],
    own: pd.Series,
    every: pd.Series,
    labels: pd.Series,
    roles: pd.Series | None = None,
    reached: set[str] | None = None,
) -> dict[str, float]:
    """Metrics for one request's proposals (+ deep merchants reached by the trace)."""
    roles = roles if roles is not None else pd.Series(dtype=str)
    reached = reached or set()
    out = {
        "deep_merchants_reached": float(sum(roles.get(a) in DEEP_ROLES for a in reached)),
        "deep_merchants_held": float(
            sum(roles.get(h.account_id) in DEEP_ROLES for h in holds if h.amount > 0)
        ),
        "tainted_in_system": float(own.sum()),
        "tainted_held": 0.0,
        "innocent_inr_held": 0.0,
        "held_inr": 0.0,
        "accounts_held": 0.0,
        "innocent_accounts_held": 0.0,
        "innocent_flagged": 0.0,
        "mules_flagged_innocent": 0.0,
    }
    for h in holds:
        if h.amount <= 0:
            continue
        mule = labels.get(h.account_id) == Label.MULE.value
        out["held_inr"] += h.amount
        out["accounts_held"] += 1
        out["tainted_held"] += min(h.amount, float(own.get(h.account_id, 0.0)))
        out["innocent_inr_held"] += max(0.0, h.amount - float(every.get(h.account_id, 0.0)))
        out["innocent_accounts_held"] += 0 if mule else 1
        out["innocent_flagged"] += 1 if (not mule and h.likely_innocent) else 0
        out["mules_flagged_innocent"] += 1 if (mule and h.likely_innocent) else 0
    return out


def summarise(per_request: list[dict[str, Any]]) -> dict[str, float]:
    """Totals over requests, plus the capture ratio (tainted held / still in system)."""
    frame = pd.DataFrame(per_request)
    totals = frame.drop(columns=["request_id"], errors="ignore").sum(numeric_only=True)
    out = {str(k): float(v) for k, v in totals.items()}
    out["capture"] = (
        out["tainted_held"] / out["tainted_in_system"] if out["tainted_in_system"] else 0.0
    )
    out["requests"] = float(len(frame))
    return out


class MergedHolds:
    """Holds of several complaints merged per account, as the SOP engine's ledger does.

    Each complaint adds a line capped at balance minus the account's earlier lines
    (ledger total <= balance). Innocent ₹ is the part of a line beyond what is left of the
    account's true taint from all complaints after its earlier lines; capture counts only
    the line's own complaint's taint, so it stays comparable with the per-request view.
    """

    def __init__(self) -> None:
        self.held: dict[str, float] = {}
        self.lines: dict[str, int] = {}
        self.flagged: set[str] = set()  # accounts with a line flagged likely innocent
        self.out = {"tainted_held": 0.0, "innocent_inr_held": 0.0, "held_inr": 0.0,
                    "cut_by_cap": 0.0, "tainted_in_system": 0.0}  # fmt: skip

    def add(
        self,
        holds: list[HoldProposal],
        balance: Callable[[str], float],
        own: pd.Series,
        every: pd.Series,
    ) -> None:
        self.out["tainted_in_system"] += float(own.sum())
        for h in holds:
            if h.amount <= 0:
                continue
            a, prior = h.account_id, self.held.get(h.account_id, 0.0)
            line = min(h.amount, max(max(balance(a), 0.0) - prior, 0.0))
            self.out["cut_by_cap"] += h.amount - line
            if line <= 0:
                continue
            any_taint = min(line, max(float(every.get(a, 0.0)) - prior, 0.0))
            self.out["tainted_held"] += min(any_taint, float(own.get(a, 0.0)))  # its own victim
            self.out["innocent_inr_held"] += line - any_taint
            self.out["held_inr"] += line
            self.held[a] = prior + line
            self.lines[a] = self.lines.get(a, 0) + 1
            if h.likely_innocent:
                self.flagged.add(a)

    def summary(self, labels: pd.Series) -> dict[str, float]:
        out = dict(self.out)
        out["capture"] = (
            out["tainted_held"] / out["tainted_in_system"] if out["tainted_in_system"] else 0.0
        )
        out["accounts_held"] = float(len(self.held))
        out["innocent_accounts_held"] = float(
            sum(labels.get(a) != Label.MULE.value for a in self.held)
        )
        out["innocent_flagged"] = float(
            sum(labels.get(a) != Label.MULE.value for a in self.held if a in self.flagged)
        )  # innocent accounts the "likely innocent" review flag catches
        out["multi_complaint_accounts"] = float(sum(n >= 2 for n in self.lines.values()))
        return out
