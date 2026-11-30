"""Hold calculator: traced money -> HoldProposal per account (DESIGN.md §3, ADR-037).

Hold = min(traced money still in the account, its current balance), on the amount
(scope from the policy file, R3). A long-held account with steady genuine credits whose
traced share is small is flagged "likely innocent - review before holding". Nothing
here places a hold: proposals need recorded human approval (ADR-003).
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from mule_sop.config import load_yaml
from mule_sop.schemas import HoldProposal
from mule_sop.tracing.ledger import Ledger
from mule_sop.tracing.trace import Rule, Traced, TraceResult, TraceSettings


class InnocentSettings(BaseModel):
    min_age_days: float = Field(ge=0)
    min_prior_credit_days: int = Field(ge=0)
    max_traced_share: float = Field(gt=0, le=1)


class BaselineSettings(BaseModel):
    max_hops: int = Field(gt=0)


class TracingParams(BaseModel):
    """`configs/tracing.yaml`."""

    rule: Rule
    rules: list[Rule]
    decay: float
    min_confidence: float
    max_hops: int
    min_amount: float
    likely_innocent: InnocentSettings
    baseline: BaselineSettings

    def trace_settings(self, rule: Rule | None = None) -> TraceSettings:
        """Trace settings for one allocation rule (default: the configured one)."""
        return TraceSettings(
            rule=rule or self.rule,
            decay=self.decay,
            min_confidence=self.min_confidence,
            max_hops=self.max_hops,
            min_amount=self.min_amount,
        )


def load_tracing_params(path: Path = Path("configs/tracing.yaml")) -> TracingParams:
    """Load and validate tracing settings."""
    return TracingParams.model_validate(load_yaml(path))


def hold_scope(
    policy_file: Path = Path("configs/policy/india_rbi_2026.yaml"),
) -> Literal["amount", "account"]:
    """Default hold scope from the policy file (`hold.default_scope`, R3)."""
    scope = load_yaml(policy_file)["hold"]["default_scope"]
    if scope not in ("amount", "account"):
        raise ValueError(f"unknown hold scope {scope!r}")
    return "amount" if scope == "amount" else "account"


def inr(value: float) -> str:
    """Rupees in Indian units: ₹3.2L, ₹1.5Cr, ₹45,000."""
    if value >= 1e7:
        return f"₹{value / 1e7:.1f}Cr"
    if value >= 1e5:
        return f"₹{value / 1e5:.1f}L"
    whole = f"{value:.0f}"
    if len(whole) <= 3:
        return f"₹{whole}"
    head, tail = whole[:-3], whole[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join([head, *groups, tail]) if head else "₹" + ",".join([*groups, tail])


def _credits(ledger: Ledger, account: str, limit: int) -> tuple[np.ndarray, np.ndarray]:
    rows = ledger.rows_of.get(account, np.array([], dtype=int))
    rows = rows[(ledger.dst[rows] == account) & (ledger.ts[rows] <= limit)]
    return rows, ledger.amount[rows]


def likely_innocent(
    state: Traced, account: str, ledger: Ledger, open_date: pd.Timestamp | None,
    until: pd.Timestamp, s: InnocentSettings,
) -> tuple[bool, str]:  # fmt: skip
    """(flag, sentence): long history + credits on several days before + small traced share."""
    rows, amounts = _credits(ledger, account, int(until.value))
    before = rows[rows < state.first_row]
    prior = len(np.unique(ledger.ts[before] // (86_400 * 10**9)))  # distinct credit days
    share = state.received / amounts.sum() if amounts.sum() > 0 else 1.0
    age = (until - open_date).days if open_date is not None else 0
    flag = bool(
        age >= s.min_age_days and prior >= s.min_prior_credit_days and share < s.max_traced_share
    )
    text = (
        f"Likely innocent - review before holding: account open {age / 365:.1f} years, "
        f"credits on {prior} days before the traced money, traced funds are {share:.0%} of "
        "its credits."
    )
    return flag, text


def hold_proposals(
    result: TraceResult,
    ledger: Ledger,
    open_dates: dict[str, pd.Timestamp],
    request_id: str,
    until: pd.Timestamp,
    s: TracingParams,
    scope: Literal["amount", "account"] = "amount",
) -> list[HoldProposal]:
    """One proposal per account still holding traced money (largest first)."""
    out = []
    for account, state in result.accounts.items():
        if state.amount <= 0.005:
            continue
        balance = max(ledger.balance_at(account, until), 0.0)
        amount = round(min(state.amount, balance), 2)
        if amount <= 0:
            continue
        flag, why = likely_innocent(
            state, account, ledger, open_dates.get(account), until, s.likely_innocent
        )
        hop_word = "hop" if state.hops == 1 else "hops"
        reasons = [
            f"{inr(amount)} of the {inr(balance)} balance traced from complaint {request_id} "
            f"via {state.hops} {hop_word}; confidence {state.confidence:.2f}.",
            "Path: " + " -> ".join(state.path) + ".",
        ]
        if flag:
            reasons.append(why)
        out.append(
            HoldProposal(
                account_id=account,
                scope=scope,
                amount=amount,
                trace_path=state.path,
                confidence=round(min(max(state.confidence, 0.0), 1.0), 4),
                reasons=reasons,
                likely_innocent=flag,
            )  # fmt: skip
        )
    return sorted(out, key=lambda p: p.amount, reverse=True)


def naive_holds(
    reached: dict[str, tuple[int, int]],
    ledger: Ledger,
    reported: float,
    request_id: str,
    until: pd.Timestamp,
    open_dates: dict[str, pd.Timestamp],
    s: TracingParams,
) -> list[HoldProposal]:
    """Baseline: hold the full disputed amount (up to the balance) wherever it reached.

    The likely-innocent flag is scored here too (ADR-038), taking the transfer that
    reached the account as its "traced" money.
    """
    out = []
    for account, (hops, row) in reached.items():
        balance = max(ledger.balance_at(account, until), 0.0)
        amount = round(min(reported, balance), 2)
        if amount <= 0:
            continue
        arrived = Traced(received=float(ledger.amount[row]), first_row=row)
        flag, why = likely_innocent(
            arrived, account, ledger, open_dates.get(account), until, s.likely_innocent
        )
        reasons = [f"Naive baseline: {inr(amount)} held, {hops} hops from complaint {request_id}."]
        out.append(
            HoldProposal(
                account_id=account,
                amount=amount,
                trace_path=[account],
                confidence=1.0,
                reasons=[*reasons, why] if flag else reasons,
                likely_innocent=flag,
            )  # fmt: skip
        )
    return out
