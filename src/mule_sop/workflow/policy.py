"""Typed policy profile (configs/policy/*.yaml). Rule IDs refer to docs/REGULATORY.md."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from mule_sop.config import load_yaml


class Approval(BaseModel):
    min_level: str  # R2: "appropriately higher level"
    maker_checker: bool  # R2: the proposer cannot approve
    levels: list[str]  # bank's ladder, lowest first

    def rank(self, level: str) -> int:
        """Position on the ladder; unknown levels rank below everyone."""
        return self.levels.index(level) if level in self.levels else -1


class Hold(BaseModel):
    default_scope: Literal["amount", "account"]  # R3
    account_level_requires_second_approver: bool  # R3
    account_level_requires_reason: bool  # R3


class Notice(BaseModel):
    digital_deadline_hours: float = Field(gt=0)  # R4 "promptly": bank interpretation, VERIFY
    physical_deadline: str  # R4: "end_of_next_working_day"
    must_include: list[str]  # R4


class Timers(BaseModel):
    explanation_days: int = Field(gt=0)  # R5
    explanation_starts_from: Literal["hold", "notice"]  # 68(3): from the hold
    no_response_referral_days: int = Field(gt=0)  # 68(4): from the notice date
    decision_days: int = Field(gt=0)  # 68(4): from the explanation received
    police_window_days: int = Field(gt=0)  # R10
    on_no_reply: str  # R7
    on_release_blocked: str  # R10


class Referral(BaseModel):
    target: str  # definition (viiia): "Jurisdictional Police Authority"
    channel: str  # routed via NCRP-CFCFRMS ...
    fallback: str  # ... else the station with jurisdiction over the servicing branch


class Directions(BaseModel):
    sources: list[str]  # 68(7): police, court, tribunal, other competent authority


class Records(BaseModel):
    retention_years: int = Field(gt=0)  # R12
    retention_starts_from: str  # R12


class Grievance(BaseModel):
    resolution_days: int = Field(gt=0)  # R13
    acknowledge: str  # R13


class Calendar(BaseModel):
    weekend: list[str]  # R4 working days
    holidays: list[date]


class Policy(BaseModel):
    """One jurisdiction's SOP values; code reads every deadline and rule from here."""

    profile: str
    approval: Approval
    hold: Hold
    notice: Notice
    timers: Timers
    referral: Referral
    directions: Directions
    records: Records
    grievance: Grievance
    calendar: Calendar


def load_policy(path: Path = Path("configs/policy/india_rbi_2026.yaml")) -> Policy:
    """Load and validate the policy profile."""
    return Policy.model_validate(load_yaml(path))
