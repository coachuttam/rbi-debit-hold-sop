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

import numpy as np
import pandas as pd

from mule_sop.app.data import MASKED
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


def sent(ledger: Ledger, a: str, b: str, after: int, until: int) -> float:
    """Everything a sent to b after the victim's payment, up to the trace time: the traced
    money is part of it when other money was mixed in."""
    total = 0.0
    for r in ledger.rows_of.get(a, np.array([], dtype=int)):
        if (
            str(ledger.src[r]) == a
            and str(ledger.dst[r]) == b
            and after < int(ledger.ts[r]) <= until
        ):
            total += float(ledger.amount[r])
    return total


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
    traced_in = {a: s.received for a, s in result.accounts.items()}
    start = ledger.position[txn]
    return {
        "until": _iso(until),
        "victim_edge": _edge(ledger, start),
        "ours": _holds(ours, labels),
        "ours_edges": [
            {
                "src": a,
                "dst": b,
                "amount": float(traced_in.get(b, 0.0)),
                "sent": sent(ledger, a, b, int(ledger.ts[start]), int(until.value)),
            }
            for a, b in sorted(ours_paths)
        ],  # amount: traced money that reached b; sent: all a paid b in the window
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


def _demo_candidates(
    cases: list[dict[str, Any]], str_dir: Path
) -> list[tuple[dict[str, Any], int, int]]:
    """Referred police cases on new accounts with a pre-generated STR on file:
    (case, hops from the victim to the case's account, flagged LLM sentences)."""
    by_id = {c["case_id"]: c for c in cases}
    out = []
    for path in sorted(str_dir.glob("*_referral.json")):
        ref = json.loads(path.read_text())
        c = by_id.get(ref["case_id"])
        if not (
            c is not None and c["account_id"] == ref["account_id"] and c["flow"] == "police"
            and c["account_age_days"] is not None and c["account_age_days"] < NEW_ACCOUNT_DAYS
            and "referral" in c["times"]
        ):  # fmt: skip
            continue
        hops = min(len(s.get("trace_path", [])) for s in c["sources"] if s.get("kind") == "police")
        ckpt = str_dir / "checkpoints" / f"{c['case_id']}.json"
        checks = json.loads(ckpt.read_text())["draft"]["checks"] if ckpt.exists() else []
        out.append((c, hops, sum(bool(k["problems"]) for k in checks)))
    return out


def demo_picks(
    cases: list[dict[str, Any]], requests: list[dict[str, Any]], str_dir: Path
) -> dict[str, Any]:
    """The scripted demo's case and late request, chosen by fixed rules (ADR-047).

    Case: a referred police case on a new account with an STR on file, preferring money
    that moved 2-3 hops before reaching the account, then exactly one flagged LLM sentence
    (so the demo shows a CHECK), then the lowest case id. If no case moved 2-3 hops, the
    first candidate is used and the demo says the money was still in the first account.
    """
    found = _demo_candidates(cases, str_dir)

    def rank(item: tuple[dict[str, Any], int, int]) -> tuple[int, int, str]:
        c, hops, flagged = item
        return (0 if 2 <= hops <= 3 else 1, 0 if flagged == 1 else 1, c["case_id"])

    best = min(found, key=rank) if found else None
    late = None
    most = -1
    for r in requests:
        ours, naive = r["late"]["ours"], r["late"]["naive"]
        unflagged = [h for h in ours if h["innocent"] and not h["likely_innocent"]]
        n = sum(h["innocent"] for h in naive)
        if not unflagged and n > most:
            late, most = r["request_id"], n
    return {
        "case_id": best[0]["case_id"] if best else None,
        "case_hops": best[1] if best else None,
        "moved_2_3_hops": bool(best and 2 <= best[1] <= 3),
        "flagged_sentences": best[2] if best else None,
        "late_request_id": late, "late_days": LATE_DAYS,
    }  # fmt: skip


def display_ids(texts: list[str]) -> dict[str, str]:
    """Neutral display ids (ACC-nnnn) for every account except victims and shops.

    Display only: mule, beneficiary, layer and other simulated account ids reveal the
    simulation's labels, so the app shows a shuffled neutral id instead (fixed seed).
    """
    import random

    found = sorted({m for t in texts for m in MASKED.findall(t)})
    random.Random(0).shuffle(found)
    return {acc: f"ACC-{i + 1:04d}" for i, acc in enumerate(found)}


def write_demo_request(folder: Path) -> Path:
    """The demo's late request alone (the docs cite it; requests.json is too large to track)."""
    meta = json.loads((folder / "meta.json").read_text())
    rid = meta["demo"]["late_request_id"]
    req = next(r for r in json.loads((folder / "requests.json").read_text())
               if r["request_id"] == rid)  # fmt: skip
    path = folder / "demo_request.json"
    path.write_text(json.dumps(req, indent=1, default=str))
    return path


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
    str_dir = Path(settings.output_dir) / "str"
    str_texts = [f.read_text() for f in [*str_dir.glob("*.*"), *str_dir.glob("checkpoints/*")]]
    meta = {
        "seed": SEED, "start": cfg["start"], "horizon_days": cfg["horizon_days"],
        "audit_path": str(out / f"audit_seed{SEED}.sqlite"),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "summary": summary,
        "demo": demo_picks(cases, requests, Path(settings.output_dir) / "str"),
        "display_ids": display_ids([json.dumps(cases), json.dumps(requests), *str_texts]),
    }  # fmt: skip
    grievances = [vars(g) for g in sim.grievances.items.values()]  # 68(9) MIS
    (out / "grievances.json").write_text(json.dumps(grievances, default=str))
    (out / "cases.json").write_text(json.dumps(cases, default=str))
    (out / "requests.json").write_text(json.dumps(requests, default=str))
    (out / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
    write_demo_request(out)
    print(f"{len(cases)} cases, {len(requests)} requests, demo {meta['demo']}, "
          f"{time.time() - t0:.0f} s -> {out}")  # fmt: skip


if __name__ == "__main__":
    main()
