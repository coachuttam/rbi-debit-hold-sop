"""Demo bundle for the offline app: `python -m mule_sop.app.prepare` (ADR-047).

Runs seed 42 once (90-day SOP simulation; every police request traced with the default rule
and the naive baseline, at receipt and 7 days after the victim credit) and writes small JSON
files to `$OUTPUT_DIR/app/`. The app only reads them; it never simulates or traces.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from mule_sop.config import Settings
from mule_sop.schemas import HoldProposal, Label
from mule_sop.tracing.hold import hold_proposals, hold_scope, load_tracing_params, naive_holds
from mule_sop.tracing.ledger import Ledger
from mule_sop.tracing.trace import naive_trace, trace
from mule_sop.workflow.simulate import build_simulation, metrics

SEED = 42
LATE_DAYS = 7  # the demo's late police request (ADR-038 delay scenario)
NEW_ACCOUNT_DAYS = 30


def _iso(value: Any) -> str | None:
    return None if value is None else pd.Timestamp(value).isoformat()


def _edge(ledger: Ledger, row: int) -> dict[str, Any]:
    return {"txn_id": str(ledger.txn_ids[row]), "src": str(ledger.src[row]),
            "dst": str(ledger.dst[row]), "amount": float(ledger.amount[row]),
            "ts": _iso(int(ledger.ts[row]))}  # fmt: skip


def _holds(holds: list[HoldProposal], labels: pd.Series) -> list[dict[str, Any]]:
    return [
        h.model_dump() | {"innocent": labels.get(h.account_id) != Label.MULE.value}
        for h in holds
        if h.amount > 0
    ]


def trace_request(
    req: dict[str, Any], until: pd.Timestamp, ledger: Ledger, opened: dict[str, Any],
    labels: pd.Series, scope: Literal["amount", "account"],
) -> dict[str, Any]:  # fmt: skip
    """Ours (default rule) and naive at `until`: holds plus the edges to draw."""
    p = load_tracing_params()
    txn, request_id = str(req["txn_id"]), str(req["request_id"])
    reported = float(str(req["reported_amount"]))
    result = trace(ledger, txn, reported, until, p.trace_settings())
    ours = hold_proposals(result, ledger, opened, request_id, until, p, scope)
    reach = naive_trace(ledger, txn, until, p.baseline.max_hops)
    naive = naive_holds(reach, ledger, reported, request_id, until, opened, p)
    ours_paths = {(a, b) for h in ours for a, b in zip(h.trace_path, h.trace_path[1:])}  # noqa: B905
    start = ledger.position[txn]
    return {
        "until": _iso(until),
        "victim_edge": _edge(ledger, start),
        "ours": _holds(ours, labels),
        "ours_edges": [{"src": a, "dst": b} for a, b in sorted(ours_paths)],
        "naive": _holds(naive, labels),
        "naive_edges": [_edge(ledger, row) for _, row in reach.values()],
    }


def case_record(sim: Any, case: Any, opened: dict[str, Any]) -> dict[str, Any]:
    hold = case.times.get("hold")
    open_date = opened.get(case.account_id)
    when = pd.Timestamp(hold or sim.clock.now())
    age = None if open_date is None else (when - pd.Timestamp(open_date)).days
    return {
        "case_id": case.case_id, "account_id": case.account_id, "flow": case.flow,
        "state": str(case.state), "score": case.score, "digital_contact": case.digital_contact,
        "account_age_days": age, "group": sim.group(case.account_id),
        "response": sim.responses.get(case.case_id),
        "times": {k: _iso(v) for k, v in case.times.items()},
        "deadlines": {k: _iso(v) for k, v in case.deadlines.items()},
        "close_reason": case.close_reason, "missed": list(case.missed),
        "edd_satisfactory": case.edd_satisfactory,
        "lines": [{"source_id": x.source_id, "amount": x.amount, "placed_at": _iso(x.placed_at),
                   "status": x.status, "closed_at": _iso(x.closed_at)} for x in case.lines],
        "alerts": [{"name": a, "at": _iso(t)} for a, t in case.alerts],
        "acted": {k: _iso(v) for k, v in case.acted.items()},
        "reminders": [{"day": d, "at": _iso(t)} for d, t in case.reminders],
        "history": [{"at": _iso(t), "from": a, "to": b} for t, a, b in case.history],
        "sources": sim.sources.get(case.case_id, []),
    }  # fmt: skip


def demo_picks(
    cases: list[dict[str, Any]], requests: list[dict[str, Any]], str_dir: Path
) -> dict[str, Any]:
    """The scripted demo's case and late request, chosen by rule (ADR-047)."""
    by_id = {c["case_id"]: c for c in cases}
    case_pick = None
    for path in sorted(str_dir.glob("*_referral.json")):
        ref = json.loads(path.read_text())
        c = by_id.get(ref["case_id"])
        if (
            c is not None and c["account_id"] == ref["account_id"] and c["flow"] == "police"
            and c["account_age_days"] is not None and c["account_age_days"] < NEW_ACCOUNT_DAYS
            and "referral" in c["times"]
        ):  # fmt: skip
            case_pick = c["case_id"]
            break
    late = None
    best = -1
    for r in requests:
        ours, naive = r["late"]["ours"], r["late"]["naive"]
        unflagged = [h for h in ours if h["innocent"] and not h["likely_innocent"]]
        n = sum(h["innocent"] for h in naive)
        if not unflagged and n > best:
            late, best = r["request_id"], n
    return {"case_id": case_pick, "late_request_id": late, "late_days": LATE_DAYS}


def main() -> None:
    t0 = time.time()
    settings = Settings()
    out = Path(settings.output_dir) / "app"
    out.mkdir(parents=True, exist_ok=True)
    sim, world, cfg, _, _ = build_simulation(settings, SEED, out)
    sim.run()
    end = datetime.fromisoformat(cfg["start"]) + timedelta(days=cfg["horizon_days"])
    labels = world.labels.set_index("account_id")["label"]
    opened = dict(zip(world.accounts["account_id"], world.accounts["open_date"], strict=True))
    scope = hold_scope(settings.policy_file)
    cases = [case_record(sim, c, opened) for c in sim.engine.cases.values()]
    requests = []
    rows = world.police_requests.sort_values("received_ts").to_dict("records")
    for req in [{str(k): v for k, v in r.items()} for r in rows]:
        received = pd.Timestamp(str(req["received_ts"]))
        late = pd.Timestamp(str(req["txn_ts"])) + pd.Timedelta(days=LATE_DAYS)
        requests.append({
            "request_id": str(req["request_id"]), "txn_id": str(req["txn_id"]),
            "reported_amount": float(str(req["reported_amount"])),
            "txn_ts": _iso(req["txn_ts"]), "received_ts": _iso(received),
            "receipt": trace_request(req, received, sim.ledger, opened, labels, scope),
            "late": trace_request(req, late, sim.ledger, opened, labels, scope),
        })  # fmt: skip
    summary = {k: v for k, v in metrics(sim, end).items() if not isinstance(v, dict)}
    meta = {
        "seed": SEED, "start": cfg["start"], "horizon_days": cfg["horizon_days"],
        "audit_path": str(out / f"audit_seed{SEED}.sqlite"),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "summary": summary,
        "demo": demo_picks(cases, requests, Path(settings.output_dir) / "str"),
    }  # fmt: skip
    (out / "cases.json").write_text(json.dumps(cases, default=str))
    (out / "requests.json").write_text(json.dumps(requests, default=str))
    (out / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
    print(f"{len(cases)} cases, {len(requests)} requests, demo {meta['demo']}, "
          f"{time.time() - t0:.0f} s -> {out}")  # fmt: skip


if __name__ == "__main__":
    main()
