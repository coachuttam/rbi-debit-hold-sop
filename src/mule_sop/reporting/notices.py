"""Customer notices (E) for a debit hold: SMS, email and letter (R4, R11).

Every notice carries the four items the policy requires (`notice.must_include`):
reasons, the removal process, the officer's contact, and the request for an
explanation with its due date. Account numbers are masked. Contact details come from
configs/bank.yaml (placeholders only).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from mule_sop.config import load_yaml

Channel = Literal["sms", "email", "letter"]


class Officer(BaseModel):
    title: str
    email: str
    phone: str
    address: str


class Bank(BaseModel):
    bank_name: str
    nodal_officer: Officer
    removal_process_url: str


def load_bank(path: Path = Path("configs/bank.yaml")) -> Bank:
    """Bank placeholders for notices and grievances."""
    return Bank.model_validate(load_yaml(path))


@dataclass
class Notice:
    channel: Channel
    subject: str
    body: str
    includes: set[str]  # which required items were rendered


def mask(account_id: str) -> str:
    """Show only the last four characters."""
    return "XX" + account_id[-4:]


def _rupees(amount: float) -> str:
    return f"₹{amount:,.2f}"


def render_notice(
    channel: Channel, bank: Bank, case_id: str, account_id: str, amount: float,
    reasons: list[str], explanation_due: datetime, *, decision_days: int,
) -> Notice:  # fmt: skip
    """One notice in the channel's format, with the R4 items. `decision_days` is the R6
    timer from the policy file (`timers.decision_days`), never typed here."""
    o, acct, held = bank.nodal_officer, mask(account_id), _rupees(amount)
    due = explanation_due.strftime("%d %b %Y")
    why = reasons[0] if reasons else "activity linked to a reported fraud"
    contact = f"{o.title}, {o.email}, {o.phone}"
    includes = {"reasons", "removal_process", "officer_contact", "explanation_request"}
    if channel == "sms":
        body = (
            f"{bank.bank_name}: {held} in a/c {acct} is on hold. Reason: {why[:90].rstrip('.')}. "
            f"Please explain by {due}. Removal: {bank.removal_process_url} "
            f"Contact: {o.email} {o.phone} Ref {case_id}"
        )
        return Notice("sms", f"Hold on a/c {acct}", body, includes)
    lines = [
        "Dear Customer,",
        "",
        f"We have placed a debit hold of {held} on your account {acct} (reference {case_id}).",
        "",
        "Why: " + ("; ".join(reasons) if reasons else why),
        "",
        f"Please explain these transactions, with any documents, by {due}. "
        "If we do not hear from you by then, the hold continues and we must report it to "
        "the police.",
        "",
        f"How to have the hold removed: follow {bank.removal_process_url}, or visit your "
        "branch with your explanation and documents. We decide within "
        f"{decision_days} days of receiving it.",  # R6
        "",
        f"Contact: {contact}, {o.address}.",
        "",
        f"{bank.bank_name}",
    ]
    subject = f"Debit hold on your account {acct} - explanation needed by {due}"
    return Notice(channel, subject, "\n".join(lines), includes)


def render_direction_notice(
    channel: Channel, bank: Bank, case_id: str, account_id: str, authority: str, kind: str
) -> Notice:
    """Notice that an authority's direction was followed (R11)."""
    o = bank.nodal_officer
    action = "continue the hold" if kind == "continue" else "release the hold"
    body = (
        f"{bank.bank_name}: on the direction of {authority} we will {action} on a/c "
        f"{mask(account_id)} (ref {case_id}). Contact: {o.email} {o.phone}"
    )
    return Notice(channel, f"Direction on a/c {mask(account_id)}", body, {"officer_contact"})


def render_reminder(
    channel: Channel, bank: Bank, case_id: str, account_id: str, explanation_due: datetime
) -> Notice:
    """Reminder during the explanation window (ADR-042)."""
    o = bank.nodal_officer
    body = (
        f"{bank.bank_name}: reminder - please explain the transactions on a/c "
        f"{mask(account_id)} by {explanation_due:%d %b %Y} (ref {case_id}). "
        f"How: {bank.removal_process_url} Contact: {o.email} {o.phone}"
    )
    return Notice(channel, f"Reminder: explanation due {explanation_due:%d %b %Y}", body,
                  {"removal_process", "officer_contact", "explanation_request"})  # fmt: skip


UPDATES = {  # customer notices after the hold notice (68(5), 68(7), 68(8))
    "decision": "We have decided on your explanation: {detail}.",
    "direction": "We have acted on a direction from a competent authority: {detail}.",
    "outcome": "The period for police directions after our report has ended: {detail}.",
}


def render_update(
    channel: Channel, bank: Bank, case_id: str, account_id: str, kind: str, detail: str
) -> Notice:
    """A follow-up customer notice: the decision (68(5)), an authority direction (68(7)) or
    the day-31 outcome (68(8)), with the officer contact."""
    o, acct = bank.nodal_officer, mask(account_id)
    body = (f"{bank.bank_name}: a/c {acct}. {UPDATES[kind].format(detail=detail)} "
            f"Questions: {o.email} {o.phone} Ref {case_id}")  # fmt: skip
    return Notice(channel, f"Update on the hold on a/c {acct}", body, {"officer_contact"})
