"""SOP workflow engine (D): states, maker-checker, hold ledger, timers (DESIGN.md §4).

Rule IDs refer to docs/REGULATORY.md; every value comes from the policy profile.

- One case per account and open episode. Inputs: a tracing `HoldProposal` per police
  complaint (police flow) or a detection alert (bank flow). A later complaint on an
  already-held account adds a ledger line; the case's timers run from its first hold.
- Maker-checker (R2): the maker cannot approve; the checker's level must reach
  `approval.min_level`. Account-level holds (R3) also need a reason and a second,
  different approver.
- Hold ledger: one line per complaint; the active total never exceeds the balance
  (a new line is capped at balance minus other active lines); release per complaint.
- Timers in calendar days from the injected clock (R5, R6, R10): a deadline is the end
  of day D + N. `tick()` runs at the start of a day and acts on deadlines already past:
  no explanation -> REFERRED (R7) -> EDD (R9); day 31 after referral with no direction
  -> RELEASED if EDD satisfactory, else INOPERATIVE_RULES (R10). Bank-side deadlines
  (notice R4, decision R6, EDD) that pass are recorded as missed.
- AUTHORITY_DIRECTION from any state (R11), followed by a customer notice.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from mule_sop.config import load_yaml
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock, due_after, next_working_day_end
from mule_sop.workflow.policy import Policy


class State(StrEnum):
    FLAGGED = "FLAGGED"
    PROPOSED = "PROPOSED"
    CLOSED_NO_ACTION = "CLOSED_NO_ACTION"
    HOLD_PLACED = "HOLD_PLACED"
    NOTIFIED = "NOTIFIED"
    AWAITING_EXPLANATION = "AWAITING_EXPLANATION"
    UNDER_DECISION = "UNDER_DECISION"
    REFERRED = "REFERRED"
    EDD_IN_PROGRESS = "EDD_IN_PROGRESS"
    RELEASED = "RELEASED"
    CONTINUED_BY_ORDER = "CONTINUED_BY_ORDER"
    INOPERATIVE_RULES = "INOPERATIVE_RULES"


TERMINAL = {
    State.CLOSED_NO_ACTION,
    State.RELEASED,
    State.CONTINUED_BY_ORDER,
    State.INOPERATIVE_RULES,
}
ALLOWED: dict[State, set[State]] = {
    State.FLAGGED: {State.PROPOSED, State.CLOSED_NO_ACTION},
    State.PROPOSED: {State.HOLD_PLACED, State.CLOSED_NO_ACTION},
    State.HOLD_PLACED: {State.NOTIFIED},
    State.NOTIFIED: {State.AWAITING_EXPLANATION},
    State.AWAITING_EXPLANATION: {State.UNDER_DECISION, State.REFERRED},
    State.UNDER_DECISION: {State.RELEASED, State.REFERRED},
    State.REFERRED: {State.EDD_IN_PROGRESS},
    State.EDD_IN_PROGRESS: {State.RELEASED, State.INOPERATIVE_RULES},
}
HELD = {
    State.HOLD_PLACED, State.NOTIFIED, State.AWAITING_EXPLANATION, State.UNDER_DECISION,
    State.REFERRED, State.EDD_IN_PROGRESS,
}  # fmt: skip


class ReleaseRisk(BaseModel):
    days_after_referral: list[int]
    min_score: float = Field(ge=0, le=1)


class OpsSettings(BaseModel):
    """Bank operating settings (configs/workflow.yaml), not regulatory values (ADR-041)."""

    escalate_within_hours: float = Field(gt=0)
    notice_escalate_after_hours: float = Field(gt=0)
    release_risk: ReleaseRisk
    reminder_days: list[int] = Field(default_factory=list)


def load_ops(path: Path = Path("configs/workflow.yaml")) -> OpsSettings:
    """Escalation and release-risk alert settings."""
    return OpsSettings.model_validate(load_yaml(path))


class SopError(ValueError):
    """A request the SOP does not allow (wrong state, approver, or amount)."""


@dataclass
class HoldLine:
    """One complaint's (or alert's) hold on the account."""

    source_id: str
    amount: float
    placed_at: datetime
    status: Literal["active", "released", "continued"] = "active"
    closed_at: datetime | None = None


@dataclass
class Proposal:
    source_id: str
    amount: float
    maker: str
    reasons: list[str]
    scope: Literal["amount", "account"]
    scope_reason: str | None
    approvers: list[str] = field(default_factory=list)


@dataclass
class SopCase:
    case_id: str
    account_id: str
    flow: Literal["police", "bank"]
    state: State
    digital_contact: bool
    lines: list[HoldLine] = field(default_factory=list)
    pending: list[Proposal] = field(default_factory=list)
    deadlines: dict[str, datetime] = field(default_factory=dict)
    times: dict[str, datetime] = field(default_factory=dict)  # hold, notice, explanation, ...
    edd_satisfactory: bool | None = None
    score: float | None = None  # intake risk: trace confidence or detection score
    close_reason: str | None = None
    alerts: list[tuple[str, datetime]] = field(default_factory=list)  # escalations, release risk
    reminders: list[tuple[int, datetime]] = field(default_factory=list)  # (window day, sent)
    acted: dict[str, datetime] = field(default_factory=dict)  # alert -> when staff acted
    missed: list[str] = field(default_factory=list)
    history: list[tuple[datetime, str, str]] = field(default_factory=list)

    def active_total(self) -> float:
        return sum(line.amount for line in self.lines if line.status == "active")


class SopEngine:
    """Runs SOP cases against an injected clock; every step goes to the audit store."""

    def __init__(
        self,
        policy: Policy,
        clock: ManualClock,
        audit: AuditStore,
        balance: Callable[[str, datetime], float],
        ops: OpsSettings | None = None,
    ) -> None:
        self.policy, self.clock, self.audit, self.balance = policy, clock, audit, balance
        self.ops = ops
        self.listeners: list[Callable[[SopCase, State, State], None]] = []  # e.g. STR drafts
        self.cases: dict[str, SopCase] = {}
        self._open: dict[str, str] = {}  # account -> open case id

    # -- helpers ----------------------------------------------------------------
    def _log(self, case: SopCase, actor: str, action: str, payload: dict[str, Any]) -> None:
        hold = case.times.get("hold")
        keep = None
        if hold is not None:  # R12: keep records for retention_years from the hold
            keep = hold.replace(year=hold.year + self.policy.records.retention_years)
        self.audit.append(case.case_id, self.clock.now(), actor, action, payload, keep)

    def _move(
        self, case: SopCase, to: State, actor: str, why: dict[str, Any] | None = None
    ) -> None:
        if to not in ALLOWED.get(case.state, set()):
            raise SopError(f"{case.case_id}: {case.state} -> {to} is not allowed")
        self._set(case, to, actor, why or {})

    def _set(self, case: SopCase, to: State, actor: str, why: dict[str, Any]) -> None:
        now = self.clock.now()
        case.history.append((now, str(case.state), str(to)))
        self._log(case, actor, f"{case.state}->{to}", why)
        before = case.state
        case.state = to
        for listener in self.listeners:
            listener(case, before, to)
        if to in TERMINAL:
            case.times.setdefault("closed", now)
            case.close_reason = case.close_reason or str(
                why.get("why") or why.get("reason") or why.get("kind") or to
            )
            if self._open.get(case.account_id) == case.case_id:
                del self._open[case.account_id]

    def _notify(self, case: SopCase, kind: str, clause: str, detail: str) -> None:
        """A customer notice: at the hold 68(3), on the decision 68(5), on an authority
        direction 68(7) and on the day-31 outcome 68(8)."""
        self._log(case, "system:notices", "CUSTOMER_NOTICE",
                  {"kind": kind, "clause": clause, "detail": detail})  # fmt: skip

    def _miss(self, case: SopCase, name: str) -> None:
        if name not in case.missed:
            case.missed.append(name)
            self._log(case, "system:timer", "DEADLINE_MISSED", {"deadline": name})

    def case(self, case_id: str) -> SopCase:
        return self.cases[case_id]

    # -- intake -----------------------------------------------------------------
    def flag(
        self, account_id: str, flow: Literal["police", "bank"], source_id: str, actor: str,
        details: dict[str, Any], digital_contact: bool = True, score: float | None = None,
    ) -> SopCase:  # fmt: skip
        """Open (or join) the account's case for a complaint or an alert."""
        open_id = self._open.get(account_id)
        if open_id is not None:
            case = self.cases[open_id]
            self._log(case, actor, "ANOTHER_SOURCE", {"source_id": source_id, **details})
            if score is not None:
                case.score = max(case.score or 0.0, score)
            return case
        case_id = f"CASE{len(self.cases) + 1:06d}"
        case = SopCase(case_id, account_id, flow, State.FLAGGED, digital_contact, score=score)
        self.cases[case_id] = case
        self._open[account_id] = case_id
        self._log(case, actor, "FLAGGED", {"account_id": account_id, "flow": flow,
                                           "source_id": source_id, **details})  # fmt: skip
        return case

    def propose(
        self, case_id: str, maker: str, amount: float, source_id: str, reasons: list[str],
        scope: Literal["amount", "account"] | None = None, scope_reason: str | None = None,
    ) -> None:  # fmt: skip
        """Maker proposes a hold for one complaint/alert (R2, R3)."""
        case = self.cases[case_id]
        scope = scope or self.policy.hold.default_scope  # R3: amount by default
        if (
            scope == "account"
            and self.policy.hold.account_level_requires_reason
            and not scope_reason
        ):
            raise SopError("an account-level hold needs a recorded reason (R3)")
        case.pending.append(Proposal(source_id, amount, maker, reasons, scope, scope_reason))
        payload = {"source_id": source_id, "amount": amount, "scope": scope, "reasons": reasons}
        if case.state == State.FLAGGED:
            self._move(case, State.PROPOSED, f"maker:{maker}", payload)
        else:
            self._log(case, f"maker:{maker}", "PROPOSED_LINE", payload)

    def approve(self, case_id: str, source_id: str, checker: str, level: str) -> float:
        """Checker approves a pending proposal; returns the amount placed (0 if waiting)."""
        case = self.cases[case_id]
        prop = next((p for p in case.pending if p.source_id == source_id), None)
        if prop is None:
            raise SopError(f"no pending proposal {source_id}")
        if self.policy.approval.maker_checker and checker == prop.maker:  # R2
            raise SopError("the maker cannot approve their own proposal (R2)")
        if self.policy.approval.rank(level) < self.policy.approval.rank(
            self.policy.approval.min_level
        ):
            raise SopError(f"approval needs {self.policy.approval.min_level} or above (R2)")
        if checker in prop.approvers:
            raise SopError("the same approver cannot approve twice")
        prop.approvers.append(checker)
        self._log(case, f"checker:{checker}", "APPROVED", {"source_id": source_id, "level": level})
        needed = (
            2
            if (prop.scope == "account" and self.policy.hold.account_level_requires_second_approver)
            else 1
        )
        if len(prop.approvers) < needed:  # R3: second approver for account-level holds
            return 0.0
        return self._place(case, prop)

    def reject(self, case_id: str, source_id: str, checker: str, reason: str) -> None:
        """Checker rejects a proposal; a case with nothing held closes with no action."""
        case = self.cases[case_id]
        case.pending = [p for p in case.pending if p.source_id != source_id]
        self._log(
            case, f"checker:{checker}", "REJECTED", {"source_id": source_id, "reason": reason}
        )
        if case.state == State.PROPOSED and not case.pending:
            self._move(case, State.CLOSED_NO_ACTION, f"checker:{checker}", {"reason": reason})

    def _place(self, case: SopCase, prop: Proposal) -> float:
        now = self.clock.now()
        case.pending.remove(prop)
        room = max(self.balance(case.account_id, now), 0.0) - case.active_total()
        amount = round(max(min(prop.amount, room), 0.0), 2)  # ledger total <= balance
        if amount <= 0:
            self._log(case, "system", "NOTHING_TO_HOLD", {"source_id": prop.source_id})
            if case.state == State.PROPOSED and not case.pending:
                self._move(case, State.CLOSED_NO_ACTION, "system", {"reason": "no balance"})
            return 0.0
        case.lines.append(HoldLine(prop.source_id, amount, now))
        payload = {"source_id": prop.source_id, "amount": amount, "scope": prop.scope,
                   "approvers": prop.approvers}  # fmt: skip
        if case.state != State.PROPOSED:  # a further complaint on a held account
            self._log(case, "system", "HOLD_LINE_ADDED", payload)
            return amount
        case.times["hold"] = now
        self._move(case, State.HOLD_PLACED, "system", payload)
        if case.digital_contact:  # R4 "promptly": digital within digital_deadline_hours
            case.deadlines["notice"] = now + timedelta(
                hours=self.policy.notice.digital_deadline_hours
            )
        else:  # R4: physical notice by end of next working day
            case.deadlines["notice"] = next_working_day_end(now, self.policy.calendar)
        if self.policy.timers.explanation_starts_from == "hold":  # R5
            case.deadlines["explanation"] = due_after(now, self.policy.timers.explanation_days)
        return amount

    # -- customer and bank steps --------------------------------------------------
    def send_notice(self, case_id: str, channel: str, actor: str, text: str = "") -> None:
        """Notice sent (R4); the case then awaits the explanation (R5)."""
        case = self.cases[case_id]
        now = self.clock.now()
        if now > case.deadlines["notice"] + timedelta(minutes=1):
            self._miss(case, "notice")
        case.times["notice"] = now
        self._move(case, State.NOTIFIED, actor, {"channel": channel, "chars": len(text)})
        self._notify(case, "hold", "68(3)", f"hold notice by {channel}")
        if self.policy.timers.explanation_starts_from == "notice":
            case.deadlines["explanation"] = due_after(now, self.policy.timers.explanation_days)
        # 68(4): no response within N days of the notice -> report to the police
        case.deadlines["no_response_referral"] = due_after(
            now, self.policy.timers.no_response_referral_days
        )
        self._move(case, State.AWAITING_EXPLANATION, "system")

    def receive_explanation(self, case_id: str, quality: str, actor: str) -> bool:
        """Customer explanation; True if in time (R5), else logged as late."""
        case = self.cases[case_id]
        now = self.clock.now()
        if case.state != State.AWAITING_EXPLANATION or now > case.deadlines["explanation"]:
            self._log(case, actor, "LATE_EXPLANATION", {"quality": quality})
            return False
        case.times["explanation"] = now
        case.deadlines["decision"] = due_after(now, self.policy.timers.decision_days)  # R6
        self._move(case, State.UNDER_DECISION, actor, {"quality": quality})
        return True

    def decide(self, case_id: str, outcome: Literal["release", "continue"], actor: str) -> None:
        """Bank decision after an explanation (R6): release, or continue and refer."""
        case = self.cases[case_id]
        if self.clock.now() > case.deadlines["decision"]:
            self._miss(case, "decision")
        self._notify(case, "decision", "68(5)", f"bank decision: {outcome}")
        if outcome == "release":
            self._release_all(case, actor, "bank decision")
        else:
            self._refer(case, actor, "continued after explanation (68(4))")

    def _refer(self, case: SopCase, actor: str, why: str) -> None:
        now = self.clock.now()
        case.times["referral"] = now
        self._move(case, State.REFERRED, actor, {"why": why})  # R6/R7: report to police
        window = self.policy.timers.police_window_days
        case.deadlines["police_window"] = due_after(now, window)  # R10: within 30 days
        self._move(case, State.EDD_IN_PROGRESS, "system", {"why": "EDD after referral (R9)"})

    def record_edd(self, case_id: str, satisfactory: bool, actor: str) -> None:
        """EDD outcome (R9); used on day 31 (68(8))."""
        case = self.cases[case_id]
        case.edd_satisfactory = satisfactory
        self._log(case, actor, "EDD_RESULT", {"satisfactory": satisfactory})

    def _release_all(self, case: SopCase, actor: str, why: str) -> None:
        """Release every active line. If a police order already continued another
        complaint's line, the case ends CONTINUED_BY_ORDER (same rule as
        `authority_direction`), not RELEASED."""
        now = self.clock.now()
        for line in case.lines:
            if line.status == "active":
                line.status, line.closed_at = "released", now
        if any(line.status == "continued" for line in case.lines):
            case.close_reason = f"{why}; another complaint's hold continued by order"
            self._set(case, State.CONTINUED_BY_ORDER, actor, {"why": case.close_reason})
        else:
            self._move(case, State.RELEASED, actor, {"why": why})

    def _inoperative(self, case: SopCase, why: str) -> None:
        """R10 otherwise: active lines continue under inoperative-account rules."""
        now = self.clock.now()
        for line in case.lines:
            if line.status == "active":
                line.status, line.closed_at = "continued", now
        self._move(case, State.INOPERATIVE_RULES, "system:timer", {"why": why})

    def _r10(self, case: SopCase) -> None:
        """Day 31 after the referral with no qualifying direction (68(8)): release only if
        EDD is satisfactory; otherwise (unsatisfactory or unfinished) the hold continues
        under inoperative-account rules. Never an automatic release without EDD."""
        if case.edd_satisfactory is True:
            self._notify(case, "outcome", "68(8)", "released: no direction, EDD satisfactory")
            self._release_all(case, "system:timer", "68(8): no direction, EDD satisfactory")
            return
        if case.edd_satisfactory is None:  # EDD unfinished on day 31
            self._miss(case, "edd")
            self._alert(case, "escalation:complete_edd",
                        "day 31 with EDD unfinished: hold continues; complete EDD")  # fmt: skip
        why = "EDD not satisfactory" if case.edd_satisfactory is False else "EDD unfinished"
        self._notify(case, "outcome", "68(8)", f"hold continues (inoperative rules): {why}")
        self._inoperative(case, f"68(8): {why}")

    def release_source(self, case_id: str, source_id: str, actor: str) -> None:
        """Release one complaint's line; the case is released when none remain."""
        case = self.cases[case_id]
        line = next(x for x in case.lines if x.source_id == source_id and x.status == "active")
        line.status, line.closed_at = "released", self.clock.now()
        self._log(case, actor, "LINE_RELEASED", {"source_id": source_id, "amount": line.amount})
        if case.state in HELD and case.active_total() <= 0:
            self._set(case, State.RELEASED, actor, {"why": "every complaint released"})

    def authority_direction(
        self, case_id: str, kind: Literal["continue", "release"], authority: str, actor: str,
        source_id: str | None = None,
    ) -> None:  # fmt: skip
        """A police/court/tribunal direction, from any state (R11); the customer is told.

        With `source_id` the direction covers that one complaint's line; the case keeps its
        other active lines and closes only when none remain (then CONTINUED_BY_ORDER if any
        line was continued by order, else RELEASED). Without it, every active line.
        """
        source = authority.split(":", 1)[0]
        if source not in self.policy.directions.sources:  # 68(7)
            raise SopError(f"direction from {source!r}: not one of "
                           f"{self.policy.directions.sources} (68(7))")  # fmt: skip
        case = self.cases[case_id]
        now = self.clock.now()
        status: Literal["released", "continued"] = "released" if kind == "release" else "continued"
        active = [line for line in case.lines if line.status == "active"]
        targets = [x for x in active if source_id is None or x.source_id == source_id]
        for line in targets:
            line.status, line.closed_at = status, now
        payload = {"authority": authority, "kind": kind, "from": str(case.state)}
        if source_id is not None:
            payload["source_id"] = source_id
        remaining = len(active) - len(targets)
        if not targets:  # nothing held any more: a new hold needs maker-checker again
            self._log(case, actor, "DIRECTION_WITH_NOTHING_HELD", payload)
        if remaining > 0:  # other complaints' lines stay held; the case continues
            self._log(case, actor, f"LINE_{status.upper()}_BY_DIRECTION", payload)
        else:
            continued = kind == "continue" or (
                source_id is not None and any(x.status == "continued" for x in case.lines)
            )
            target = State.CONTINUED_BY_ORDER if continued else State.RELEASED
            case.close_reason = f"authority direction: {'continue' if continued else 'release'}"
            self._set(case, target, actor, payload)
        self._notify(case, "direction", "68(7)", f"{kind} directed by {authority}")

    # -- alerts ---------------------------------------------------------------------------
    def _alert(self, case: SopCase, name: str, message: str) -> None:
        if any(a == name for a, _ in case.alerts):
            return
        case.alerts.append((name, self.clock.now()))
        self._log(case, "system:alerts", "ALERT", {"alert": name, "message": message})

    def _staff_deadlines(self, case: SopCase) -> dict[str, datetime]:
        """Deadlines the bank's staff own in the current state."""
        d = case.deadlines
        if case.state == State.HOLD_PLACED and "notice" in d and not case.digital_contact:
            return {"notice": d["notice"]}  # digital notices escalate at 2 h instead (R4)
        if case.state == State.UNDER_DECISION and "decision" in d:
            return {"decision": d["decision"]}
        if case.state == State.EDD_IN_PROGRESS and case.edd_satisfactory is None:
            return {"edd": d["police_window"]}
        return {}

    def _alerts(self, case: SopCase) -> None:
        """Escalate staff deadlines about to pass; flag day-31 release risk (ADR-041)."""
        if self.ops is None:
            return
        now = self.clock.now()
        window = timedelta(hours=self.ops.escalate_within_hours)
        hold = case.times.get("hold")
        late_notice = hold is not None and now >= hold + timedelta(
            hours=self.ops.notice_escalate_after_hours
        )
        if case.state == State.HOLD_PLACED and case.digital_contact and late_notice:  # R4
            self._alert(case, "escalation:notice", "digital notice not sent yet")
        for name, due in self._staff_deadlines(case).items():
            if now <= due <= now + window:
                self._alert(case, f"escalation:{name}", f"{name} due {due:%d %b %H:%M}, not done")
        risk = self.ops.release_risk
        referral = case.times.get("referral")
        scored = (case.score or 0.0) >= risk.min_score
        if case.state == State.EDD_IN_PROGRESS and referral is not None and scored:
            for day in risk.days_after_referral:
                if any(a.startswith("release_risk") for a in case.acted):
                    break  # a later alert only if no earlier one was acted on (ADR-042)
                if now >= due_after(referral, day - 1):  # start of day `day` after referral
                    release = self.policy.timers.police_window_days + 1  # R10
                    message = (f"no police direction: chase police; file STR before "
                               f"day-{release} release")  # fmt: skip
                    self._alert(case, f"release_risk:day{day}", message)

    def act_on_alert(self, case_id: str, alert: str, action: str, actor: str) -> None:
        """Staff record what they did about an alert (e.g. chased police, filed an STR)."""
        case = self.cases[case_id]
        case.acted[alert] = self.clock.now()
        self._log(case, actor, "ALERT_ACTED", {"alert": alert, "action": action})

    def poll(self) -> None:
        """Alerts only (escalations, release risk); safe to run any time, e.g. hourly."""
        for case in list(self.cases.values()):
            if case.state not in TERMINAL:
                self._alerts(case)

    def _reminders(self, case: SopCase) -> None:
        """Remind the customer on the configured days of the explanation window (ADR-042)."""
        if self.ops is None or case.state != State.AWAITING_EXPLANATION:
            return
        start = case.times.get(self.policy.timers.explanation_starts_from)
        if start is None:
            return
        sent = {day for day, _ in case.reminders}
        for day in self.ops.reminder_days:
            if day not in sent and self.clock.now() >= due_after(start, day - 1):
                case.reminders.append((day, self.clock.now()))
                channel = "sms" if case.digital_contact else "letter"
                self._log(case, "system:notices", "REMINDER_SENT", {"day": day, "channel": channel})

    # -- daily job ------------------------------------------------------------------
    def tick(self) -> None:
        """Start-of-day job: act on every deadline that has passed (calendar days)."""
        now = self.clock.now()
        for case in list(self.cases.values()):
            if case.state in TERMINAL:
                continue
            self._alerts(case)
            self._reminders(case)
            if case.state in TERMINAL:
                continue
            d = case.deadlines
            if case.state == State.HOLD_PLACED and now > d.get("notice", now):
                self._miss(case, "notice")  # R4
            refer_by = d.get("no_response_referral", d.get("explanation", now))
            if case.state == State.AWAITING_EXPLANATION and now > refer_by:
                self._refer(case, "system:timer", "no response within 7 days of notice (68(4))")
            if case.state == State.UNDER_DECISION and now > d.get("decision", now):
                self._miss(case, "decision")  # R6
            if case.state == State.EDD_IN_PROGRESS and now > d.get("police_window", now):
                self._r10(case)  # 68(8): counted from the referral date
