"""Shared data contracts (docs/ARCHITECTURE.md, "Core data contracts").

All account and transaction records in this project are synthetic or from public
datasets; `synthetic` says which rows the simulator made.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Label(StrEnum):
    """Account labels (docs/DATA.md)."""

    MULE = "mule"
    GENUINE_LOOKALIKE = "genuine_lookalike"
    NORMAL = "normal"


class Account(BaseModel):
    """An account with its simulated onboarding attributes."""

    account_id: str
    open_date: date
    declared_income: float = Field(ge=0)
    occupation: str
    account_type: str
    device_id: str
    phone_id: str
    synthetic: bool = True


class Transaction(BaseModel):
    """One transfer between two accounts."""

    txn_id: str
    ts: datetime
    from_acct: str
    to_acct: str
    amount: float = Field(gt=0)
    channel: str
    synthetic: bool = False


class RiskScore(BaseModel):
    """Fused risk score with readable reasons."""

    account_id: str
    score: float = Field(ge=0, le=1)
    components: dict[str, float | None]
    reasons: list[str]


class HoldProposal(BaseModel):
    """A suggested hold. Never placed without recorded human approval (ADR-003)."""

    account_id: str
    scope: Literal["amount", "account"] = "amount"
    amount: float = Field(ge=0)
    trace_path: list[str]
    confidence: float = Field(ge=0, le=1)
    reasons: list[str]
    likely_innocent: bool = False  # "review before holding" (DESIGN.md §3 step 6)


class AuditEvent(BaseModel):
    """One append-only audit record."""

    event_id: str
    case_id: str
    ts: datetime
    actor: str
    action: str
    payload_hash: str


class Case(BaseModel):
    """An SOP case; states and timers come from the policy YAML (DESIGN.md §4)."""

    case_id: str
    account_id: str
    state: str
    hold: HoldProposal | None = None
    deadlines: dict[str, datetime] = Field(default_factory=dict)
    events: list[AuditEvent] = Field(default_factory=list)
