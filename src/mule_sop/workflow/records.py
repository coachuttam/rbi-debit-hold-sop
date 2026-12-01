"""Hold records under 50(1A) (ADR-049): what the bank keeps for each hold, 5 years from it.

For one case: the hold source (the bank's own accord, or an authority's request), hold and
release dates per complaint line, the reasons, and all correspondence (customer notices,
explanations, referrals, directions, grievances), from the case and its audit log.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from mule_sop.workflow.engine import SopCase

CORRESPONDENCE = ("CUSTOMER_NOTICE", "LATE_EXPLANATION", "GRIEVANCE")


def case_fields(case: SopCase) -> dict[str, Any]:
    """The engine's case as the plain dict `export_record` reads (also the app bundle's)."""
    return {
        "case_id": case.case_id, "account_id": case.account_id, "flow": case.flow,
        "state": str(case.state), "times": {k: v.isoformat() for k, v in case.times.items()},
        "lines": [{"source_id": x.source_id, "amount": x.amount,
                   "placed_at": x.placed_at.isoformat(), "status": x.status,
                   "closed_at": x.closed_at.isoformat() if x.closed_at else None}
                  for x in case.lines],
    }  # fmt: skip


def _is_correspondence(e: dict[str, Any]) -> bool:
    action, payload = str(e["action"]), e.get("payload") or {}
    return (
        action.startswith(CORRESPONDENCE)
        or action.endswith(("->UNDER_DECISION", "->REFERRED"))
        or "authority" in payload
    )


def export_record(
    case: dict[str, Any], events: list[dict[str, Any]], retention_years: int
) -> dict[str, Any]:
    """The 50(1A) record of one case (JSON-ready)."""
    hold = case["times"].get("hold")
    keep = None
    if hold:
        start = datetime.fromisoformat(str(hold))
        keep = start.replace(year=start.year + retention_years).isoformat()
    reasons = list(dict.fromkeys(r for e in events for r in (e.get("payload") or {})
                                 .get("reasons", [])))  # fmt: skip
    return {
        "case_id": case["case_id"], "account_id": case["account_id"],
        "hold_source": "authority request" if case["flow"] == "police" else "own accord",
        "holds": [{"source_id": x["source_id"], "amount": x["amount"],
                   "hold_date": x["placed_at"], "status": x["status"],
                   "release_date": x["closed_at"] if x["status"] == "released" else None}
                  for x in case["lines"]],
        "reasons": reasons,
        "correspondence": [{"ts": str(e["ts"]), "actor": e["actor"], "action": e["action"],
                            "detail": e.get("payload")} for e in events
                           if _is_correspondence(e)],
        "retain_until": keep,
        "retention": f"{retention_years} years from the hold (50(1A))",
    }  # fmt: skip
