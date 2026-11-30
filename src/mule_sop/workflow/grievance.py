"""Grievance tracker (H): acknowledge on receipt, resolve within 30 calendar days (R13).

Each complaint goes to the nodal officer's queue, oldest due date first. The daily
job records any open grievance whose due date has passed as a missed deadline.
Every step is written to the audit store.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock, due_after
from mule_sop.workflow.policy import Policy


@dataclass
class Grievance:
    grievance_id: str
    case_id: str
    received: datetime
    acknowledged: datetime
    due: datetime
    text: str
    resolved: datetime | None = None
    outcome: str | None = None
    missed: bool = False
    escalated: bool = False


class GrievanceTracker:
    """Nodal officer's grievance queue with R13 timers."""

    def __init__(
        self,
        policy: Policy,
        clock: ManualClock,
        audit: AuditStore,
        escalate_within: timedelta | None = None,
    ) -> None:
        self.policy, self.clock, self.audit = policy, clock, audit
        self.escalate_within = escalate_within
        self.items: dict[str, Grievance] = {}

    def file(self, case_id: str, text: str, actor: str = "customer") -> Grievance:
        """Receive and acknowledge at once (R13); due in resolution_days calendar days."""
        now = self.clock.now()
        gid = f"GRV{len(self.items) + 1:06d}"
        due = due_after(now, self.policy.grievance.resolution_days)
        g = Grievance(gid, case_id, now, now, due, text)
        self.items[gid] = g
        self.audit.append(case_id, now, actor, "GRIEVANCE_RECEIVED", {"grievance_id": gid})
        self.audit.append(case_id, now, "system", "GRIEVANCE_ACKNOWLEDGED",
                          {"grievance_id": gid, "due": due.isoformat()})  # fmt: skip
        return g

    def queue(self) -> list[Grievance]:
        """Open grievances, earliest due first."""
        return sorted((g for g in self.items.values() if g.resolved is None), key=lambda g: g.due)

    def resolve(self, grievance_id: str, officer: str, outcome: str) -> None:
        """Close a grievance; late resolutions are recorded as missed."""
        g = self.items[grievance_id]
        now = self.clock.now()
        g.resolved, g.outcome = now, outcome
        g.missed = g.missed or now > g.due
        payload = {"grievance_id": grievance_id, "outcome": outcome, "late": g.missed}
        self.audit.append(g.case_id, now, f"nodal:{officer}", "GRIEVANCE_RESOLVED", payload)

    def tick(self) -> None:
        """Start-of-day job: flag open grievances past their due date (R13)."""
        now = self.clock.now()
        for g in self.queue():
            soon = self.escalate_within is not None and now <= g.due <= now + self.escalate_within
            if soon and not g.escalated:  # ADR-041: due within the escalation window
                g.escalated = True
                payload = {"alert": "escalation:grievance", "grievance_id": g.grievance_id}
                self.audit.append(g.case_id, now, "system:alerts", "ALERT", payload)
            if now > g.due and not g.missed:
                g.missed = True
                payload = {"deadline": "grievance", "grievance_id": g.grievance_id}
                self.audit.append(g.case_id, now, "system:timer", "DEADLINE_MISSED", payload)
