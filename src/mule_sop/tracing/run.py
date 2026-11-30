"""Evaluate tracing + holds on the simulated track: `python -m mule_sop.tracing.run`.

For each seed: simulate, build the ledger once, and for every police request trace
with each allocation rule and the naive baseline, then score the proposals against the
taint ground truth. Writes `$OUTPUT_DIR/tracing/report.md` and `metrics.json`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.config import LOCAL_ROW_LIMIT, Settings, load_yaml
from mule_sop.schemas import HoldProposal
from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import simulate
from mule_sop.tracing.evaluate import score_holds, summarise, taint_events, true_taint
from mule_sop.tracing.hold import (
    TracingParams,
    hold_proposals,
    hold_scope,
    load_tracing_params,
    naive_holds,
)
from mule_sop.tracing.ledger import build_ledger
from mule_sop.tracing.trace import naive_trace, trace

BASELINE = "naive_baseline"


def run_seed(settings: Settings, p: TracingParams, seed: int) -> dict[str, Any]:
    """All requests of one simulated seed, every rule and the baseline."""
    t0 = time.time()
    ev = load_yaml(Path("configs/tracing.yaml"))["evaluation"]
    params = load_params(settings.simulator_file).model_copy(update={"seed": seed}, deep=True)
    sim = simulate(
        pd.DataFrame(columns=TXN_COLUMNS), params, pd.Timestamp(ev["start"]), float(ev["span_days"])
    )
    if len(sim.transactions) > LOCAL_ROW_LIMIT:
        raise ValueError(f"{len(sim.transactions)} rows exceed {LOCAL_ROW_LIMIT}")
    ledger = build_ledger(sim.transactions, sim.accounts)
    events = taint_events(sim.taint, sim.transactions)
    labels = sim.labels.set_index("account_id")["label"]
    open_dates = dict(zip(sim.accounts["account_id"], sim.accounts["open_date"], strict=True))
    scope = hold_scope(settings.policy_file)
    rows: dict[str, list[dict[str, Any]]] = {m: [] for m in [*p.rules, BASELINE]}
    example: list[HoldProposal] = []
    for req in sim.police_requests.to_dict("records"):
        until = pd.Timestamp(str(req["received_ts"]))
        txn, request_id = str(req["txn_id"]), str(req["request_id"])
        reported = float(str(req["reported_amount"]))
        own = true_taint(events, until, txn)
        every = true_taint(events, until)
        for rule in p.rules:
            result = trace(ledger, txn, reported, until, p.trace_settings(rule))
            holds = hold_proposals(result, ledger, open_dates, request_id, until, p, scope)
            rows[rule].append({"request_id": request_id, **score_holds(holds, own, every, labels)})
            if rule == p.rule and not example and len(holds) >= 3:
                example = holds
        reach = naive_trace(ledger, txn, until, p.baseline.max_hops)
        holds = naive_holds(reach, ledger, reported, request_id, until)
        rows[BASELINE].append({"request_id": request_id, **score_holds(holds, own, every, labels)})
    return {
        "seed": seed,
        "results": {m: summarise(r) for m, r in rows.items()},
        "example": [h.model_dump() for h in example[:6]],
        "seconds": round(time.time() - t0),
        "rows": len(sim.transactions),
    }


def _cell(values: list[float], pct: bool = False, money: bool = False) -> str:
    v = np.array(values, dtype=float)
    scale = 100.0 if pct else (1e-5 if money else 1.0)
    unit = "%" if pct else ("L" if money else "")
    mean, sd = v.mean() * scale, (v.std(ddof=1) * scale if len(v) > 1 else 0.0)
    fmt = "{:,.1f}" if (pct or money) else "{:,.1f}"
    prefix = "₹" if money else ""
    return f"{prefix}{fmt.format(mean)}{unit} ± {fmt.format(sd)}{unit}"


ROWS = [
    ("tainted funds held ÷ tainted still in system", "capture", "pct"),
    ("tainted funds still in system (sum over requests)", "tainted_in_system", "money"),
    ("tainted funds held", "tainted_held", "money"),
    ("innocent ₹ held", "innocent_inr_held", "money"),
    ("total ₹ held", "held_inr", "money"),
    ("accounts held", "accounts_held", ""),
    ("innocent accounts held", "innocent_accounts_held", ""),
    ("... of which flagged likely innocent (review)", "innocent_flagged", ""),
    ("mule accounts wrongly flagged likely innocent", "mules_flagged_innocent", ""),
]


def report(runs: list[dict[str, Any]], p: TracingParams) -> str:
    """Markdown: one table, methods as columns, mean ± sd over seeds; caveats; example."""
    methods = [*p.rules, BASELINE]
    lines = [
        "# Fund tracing + hold calculator evaluation (simulated track, synthetic data)",
        "",
        f"Seeds {[r['seed'] for r in runs]}; mean ± sd over seeds; sums over every police "
        f"request (about {np.mean([r['results'][p.rule]['requests'] for r in runs]):.0f} per "
        "seed), "
        "each traced at the time the bank receives it.",
        "",
        "| | " + " | ".join(methods) + " |",
        "|---" * (len(methods) + 1) + "|",
    ]
    for label, key, kind in ROWS:
        cells = [
            _cell([r["results"][m][key] for r in runs], pct=kind == "pct", money=kind == "money")
            for m in methods
        ]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Caveats",
        "",
        "- Ground truth is the simulator's random-order taint (ADR-035): no allocation rule "
        "matches it by construction; real tracing has no ground truth at all.",
        "- Each request is traced alone at its own receipt time; holds from several complaints "
        "on one account are not merged here.",
        "- Innocent ₹ held counts money beyond the account's true taint from all complaints; "
        "other victims' money frozen under a complaint is not counted as innocent.",
        "- Genuine merchants are planted 5-10 hops deep with small tainted amounts (ADR-035); "
        "real layering is messier.",
        "- Holds are proposals only; a human approves every hold (ADR-003).",
        "",
        f"## Example proposals ({p.rule}, seed {runs[0]['seed']}, one request)",
        "",
    ]
    for h in runs[0]["example"]:
        flag = " **[review first]**" if h["likely_innocent"] else ""
        lines.append(
            f"- `{h['account_id']}` hold ₹{h['amount']:,.0f}{flag}: " + " ".join(h["reasons"])
        )
    lines += ["", "## Runs", ""]
    lines += [f"- seed {r['seed']}: {r['rows']} rows, {r['seconds']} s" for r in runs]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Every seed in `evaluation.seeds`; writes report.md and metrics.json."""
    settings = Settings()
    p = load_tracing_params()
    seeds = load_yaml(Path("configs/tracing.yaml"))["evaluation"]["seeds"]
    runs = [run_seed(settings, p, int(s)) for s in seeds]
    folder = Path(settings.output_dir) / "tracing"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(report(runs, p))
    (folder / "metrics.json").write_text(
        json.dumps({str(r["seed"]): r["results"] for r in runs}, indent=1)
    )
    print((folder / "report.md").read_text())


if __name__ == "__main__":
    main()
