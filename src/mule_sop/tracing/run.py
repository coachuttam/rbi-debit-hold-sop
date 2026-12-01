"""Evaluate tracing + holds on the simulated track: `python -m mule_sop.tracing.run`.

For each seed: simulate, build the ledger once, then trace every police request in
three scenario sets (ADR-038):

- main: each allocation rule and the naive baseline, traced when the bank receives
  the request (simulated delay 2-72 h);
- floors: the default rule at several `min_confidence` values (capture vs innocent);
- delays: the default rule and the baseline with the request arriving 0 / 3 / 7 days
  after the victim credit.

Scores against the taint ground truth; writes `$OUTPUT_DIR/tracing/report.md` and
`metrics.json`.
"""

from __future__ import annotations

import json
import sys
import time
from functools import partial
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd

from mule_sop.config import LOCAL_ROW_LIMIT, Settings, load_yaml
from mule_sop.schemas import HoldProposal
from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import simulate
from mule_sop.tracing.evaluate import (
    MergedHolds,
    score_holds,
    summarise,
    taint_events,
    true_taint,
)
from mule_sop.tracing.hold import (
    TracingParams,
    hold_proposals,
    hold_scope,
    load_tracing_params,
    naive_holds,
)
from mule_sop.tracing.ledger import Ledger, build_ledger
from mule_sop.tracing.trace import Rule, naive_trace, trace

BASELINE = "naive_baseline"
CONFIG = Path("configs/tracing.yaml")


Scenario = tuple[str, str, float, float | None]


def _scenarios(p: TracingParams, ev: dict[str, Any]) -> list[Scenario]:
    """(scenario, method, min_confidence, delay days or None = actual receipt time)."""
    out: list[Scenario] = [("main", str(m), p.min_confidence, None) for m in [*p.rules, BASELINE]]
    out += [(f"floor {f:g}", str(p.rule), float(f), None) for f in ev["floors"]]
    for d in ev["delays_days"]:
        out += [(f"day {d:g}", str(m), p.min_confidence, float(d)) for m in (p.rule, BASELINE)]
    return out


def _balance(ledger: Ledger, until: pd.Timestamp, account: str) -> float:
    return ledger.balance_at(account, until)


def run_seed(settings: Settings, p: TracingParams, seed: int) -> dict[str, Any]:
    """All requests of one simulated seed, every scenario."""
    t0 = time.time()
    ev = load_yaml(CONFIG)["evaluation"]
    params = load_params(settings.simulator_file).model_copy(update={"seed": seed}, deep=True)
    start, span = pd.Timestamp(ev["start"]), float(ev["span_days"])
    sim = simulate(pd.DataFrame(columns=TXN_COLUMNS), params, start, span)
    if len(sim.transactions) > LOCAL_ROW_LIMIT:
        raise ValueError(f"{len(sim.transactions)} rows exceed {LOCAL_ROW_LIMIT}")
    ledger = build_ledger(sim.transactions, sim.accounts)
    events = taint_events(sim.taint, sim.transactions)
    labels = sim.labels.set_index("account_id")["label"]
    roles = sim.labels.set_index("account_id")["role"]
    open_dates = dict(zip(sim.accounts["account_id"], sim.accounts["open_date"], strict=True))
    scope = hold_scope(settings.policy_file)
    scenarios = _scenarios(p, ev)
    rows: dict[tuple[str, str], list[dict[str, Any]]] = {(sc, m): [] for sc, m, _, _ in scenarios}
    example: list[HoldProposal] = []
    merged = {m: MergedHolds() for sc, m, _, _ in scenarios if sc == "main"}
    requests = sim.police_requests.sort_values("received_ts", kind="stable")  # receipt order
    for req in requests.to_dict("records"):
        txn, request_id = str(req["txn_id"]), str(req["request_id"])
        reported = float(str(req["reported_amount"]))
        truth: dict[pd.Timestamp, tuple[pd.Series, pd.Series]] = {}
        for scenario, method, floor, delay in scenarios:
            if delay is None:
                until = pd.Timestamp(str(req["received_ts"]))
            else:
                until = pd.Timestamp(str(req["txn_ts"])) + pd.Timedelta(days=delay)
            if until not in truth:
                truth[until] = (true_taint(events, until, txn), true_taint(events, until))
            own, every = truth[until]
            if method == BASELINE:
                reach = naive_trace(ledger, txn, until, p.baseline.max_hops)
                holds = naive_holds(reach, ledger, reported, request_id, until, open_dates, p)
                reached = set(reach)
            else:
                trace_settings = p.trace_settings(cast(Rule, method)).model_copy(
                    update={"min_confidence": floor}
                )
                result = trace(ledger, txn, reported, until, trace_settings)
                holds = hold_proposals(result, ledger, open_dates, request_id, until, p, scope)
                reached = {a for a, t in result.accounts.items() if t.received > 0}
                if scenario == "main" and method == p.rule and not example and len(holds) >= 3:
                    example = holds
            metrics = score_holds(holds, own, every, labels, roles, reached)
            if scenario == "main":
                merged[method].add(holds, partial(_balance, ledger, until), own, every)
            rows[(scenario, method)].append({"request_id": request_id, **metrics})
    results: dict[str, dict[str, dict[str, float]]] = {}
    for (scenario, method), per_request in rows.items():
        results.setdefault(scenario, {})[method] = summarise(per_request)
    results["merged"] = {m: mh.summary(labels) for m, mh in merged.items()}
    return {
        "seed": seed,
        "results": results,
        "example": [h.model_dump() for h in example[:6]],
        "seconds": round(time.time() - t0),
        "rows": len(sim.transactions),
    }


def _values(runs: list[dict[str, Any]], scenario: str, method: str, key: str) -> np.ndarray:
    return np.array([r["results"][scenario][method][key] for r in runs], dtype=float)


def _cell(v: np.ndarray, kind: str = "") -> str:
    units = {"pct": (100.0, "%", ""), "money": (1e-5, "L", "₹")}
    scale, unit, prefix = units.get(kind, (1.0, "", ""))
    sd = v.std(ddof=1) * scale if len(v) > 1 else 0.0
    return f"{prefix}{v.mean() * scale:,.1f}{unit} ± {sd:,.1f}{unit}"


ROWS = [
    ("stolen money held ÷ still in system", "capture", "pct"),
    ("tainted funds still in system (sum over requests)", "tainted_in_system", "money"),
    ("tainted funds held", "tainted_held", "money"),
    ("innocent ₹ held", "innocent_inr_held", "money"),
    ("total ₹ held", "held_inr", "money"),
    ("accounts held", "accounts_held", ""),
    ("innocent accounts held", "innocent_accounts_held", ""),
    ("... of which flagged likely innocent (review)", "innocent_flagged", ""),
    ("mule accounts wrongly flagged likely innocent", "mules_flagged_innocent", ""),
    ("deep merchants reached by the trace", "deep_merchants_reached", ""),
    ("deep merchants held", "deep_merchants_held", ""),
    ("accounts with 2+ complaints", "multi_complaint_accounts", ""),
    ("₹ proposed but cut by the ledger cap", "cut_by_cap", "money"),
]
MERGED = ["capture", "tainted_held", "innocent_inr_held", "held_inr", "accounts_held",
          "innocent_accounts_held", "multi_complaint_accounts", "cut_by_cap"]  # fmt: skip
SHORT = [
    "capture",
    "innocent_inr_held",
    "innocent_accounts_held",
    "accounts_held",
    "deep_merchants_reached",
]


def _table(
    runs: list[dict[str, Any]], columns: list[tuple[str, str, str]], keys: list[str]
) -> list[str]:
    """Rows = metrics, columns = (header, scenario, method)."""
    lines = ["| | " + " | ".join(c[0] for c in columns) + " |", "|---" * (len(columns) + 1) + "|"]
    for label, key, kind in [r for r in ROWS if r[1] in keys]:
        cells = [_cell(_values(runs, sc, m, key), kind) for _, sc, m in columns]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return lines


def headline(runs: list[dict[str, Any]], p: TracingParams) -> str:
    """The one-line summary: naive vs the default rule."""
    naive_n = _values(runs, "main", BASELINE, "innocent_accounts_held").mean()
    naive_inr = _values(runs, "main", BASELINE, "held_inr").mean()
    rule_n = _values(runs, "main", p.rule, "innocent_accounts_held").mean()
    rule_inr = _values(runs, "main", p.rule, "held_inr").mean()
    capture = _values(runs, "main", p.rule, "capture").mean()
    return (
        f"Naive: {naive_n:.1f} innocent accounts, ₹{naive_inr / 1e5:.1f}L held; "
        f"{p.rule.capitalize()}: {rule_n:.1f} innocent accounts, ₹{rule_inr / 1e5:.1f}L held, "
        f"{capture:.1%} of stolen money still in system captured."
    )


CAVEATS = [
    "Ground truth is the simulator's random-order taint (ADR-035): no allocation rule "
    "matches it by construction; real tracing has no ground truth at all.",
    "The main, floor and delay tables trace and score each request alone; the merged "
    "table sums lines per account (ADR-046). Day 0 means the request arrives with the "
    "victim credit (money not yet moved).",
    "Innocent ₹ held counts money beyond the account's true taint from all complaints; "
    "other victims' money frozen under a complaint is not counted as innocent.",
    "Genuine merchants are planted 5-10 hops deep with small tainted amounts (ADR-035); real "
    "layering is messier. Data ends 10 days after the start, so day-7 traces of late credits "
    "see little onward movement.",
    "The default floor was picked on these same simulated seeds (ADR-038).",
    "Holds are proposals only; a human approves every hold (ADR-003).",
]


def report(runs: list[dict[str, Any]], p: TracingParams) -> str:
    """Markdown: headline, main table, floor trade-off, delay scenarios, caveats, example."""
    ev = load_yaml(CONFIG)["evaluation"]
    n_req = np.mean([r["results"]["main"][p.rule]["requests"] for r in runs])
    lines = [
        "# Fund tracing + hold calculator evaluation (simulated track, synthetic data)",
        "",
        f"**{headline(runs, p)}**",
        "",
        f"Seeds {[r['seed'] for r in runs]}; mean ± sd over seeds; sums over every police "
        f"request (about {n_req:.0f} per seed). Default rule `{p.rule}`, decay {p.decay} per "
        f"hop, min_confidence {p.min_confidence}.",
        "",
        "## Rules vs naive baseline (traced when the bank receives the request, 2-72 h)",
        "",
    ]
    main = [(str(m), "main", str(m)) for m in [*p.rules, BASELINE]]
    per_request = [r[1] for r in ROWS if r[1] not in ("multi_complaint_accounts", "cut_by_cap")]
    lines += _table(runs, main, per_request)
    lines += [
        "",
        "## Merged across complaints (per account, ledger total <= balance; ADR-046)",
        "",
        "Complaints in receipt order; each account's lines are summed and capped at its "
        "balance, as the SOP engine's ledger does. Innocent ₹ = merged hold beyond the "
        "account's true taint from all complaints. Accounts are counted once.",
        "",
    ]
    merged_cols = [(str(m), "merged", str(m)) for m in [*p.rules, BASELINE]]
    lines += _table(runs, merged_cols, MERGED)
    lines += ["", f"## Confidence floor trade-off ({p.rule}, decay {p.decay} per hop)", ""]
    floors = [(f"min_confidence {f:g}", f"floor {f:g}", str(p.rule)) for f in ev["floors"]]
    lines += _table(runs, floors, [*SHORT, "tainted_held", "held_inr"])
    lines += ["", "## Request delay after the victim credit", ""]
    delays = [
        (f"{m} @ day {d:g}", f"day {d:g}", str(m))
        for d in ev["delays_days"]
        for m in (p.rule, BASELINE)
    ]
    lines += _table(
        runs, delays, [*SHORT, "held_inr", "innocent_flagged", "mules_flagged_innocent"]
    )
    caught = _values(runs, "main", BASELINE, "innocent_flagged")
    innocent = _values(runs, "main", BASELINE, "innocent_accounts_held")
    wrong = _values(runs, "main", BASELINE, "mules_flagged_innocent")
    share_caught = float(caught.sum()) / max(float(innocent.sum()), 1.0)
    lines += [
        "",
        "## Likely-innocent flag on the naive baseline's holds",
        "",
        f"- innocent accounts the baseline held: {_cell(innocent)}; flagged likely innocent: "
        f"{_cell(caught)} ({share_caught:.0%} over all seeds)",
        f"- mule accounts the flag wrongly marks likely innocent: {_cell(wrong)}",
        "",
        "## Caveats",
        "",
        *[f"- {c}" for c in CAVEATS],
        "",
        f"## Example proposals ({p.rule}, seed {runs[0]['seed']}, one request)",
        "",
    ]
    for h in runs[0]["example"]:
        flag = " **[review first]**" if h["likely_innocent"] else ""
        reasons = " ".join(h["reasons"])
        lines.append(f"- `{h['account_id']}` hold ₹{h['amount']:,.0f}{flag}: {reasons}")
    lines += ["", "## Runs", ""]
    lines += [f"- seed {r['seed']}: {r['rows']} rows, {r['seconds']} s" for r in runs]
    return "\n".join(lines) + "\n"


def revalidate(runs: list[dict[str, Any]], p: TracingParams, margin: float) -> list[str]:
    """Pre-registered pass rule for the defaults on fresh seeds (ADR-046 item 2)."""
    ev = load_yaml(CONFIG)["evaluation"]

    def mean(scenario: str, method: str, key: str) -> float:
        return float(_values(runs, scenario, method, key).mean())

    lines, ok = [], True
    for view in ("main", "merged"):
        for key in ("innocent_accounts_held", "innocent_inr_held"):
            d, n = mean(view, p.rule, key), mean(view, BASELINE, key)
            ok &= d < n
            lines.append(f"- {view}: {key} default {d:,.1f} vs naive {n:,.1f}: "
                         f"{'pass' if d < n else 'FAIL'}")  # fmt: skip
    cap, inn = mean("main", p.rule, "capture"), mean("main", p.rule, "innocent_accounts_held")
    others = [("main", str(m)) for m in p.rules if m != p.rule]
    others += [(f"floor {f:g}", str(p.rule)) for f in ev["floors"] if f != p.min_confidence]
    for sc, m in others:
        c, i = mean(sc, m, "capture"), mean(sc, m, "innocent_accounts_held")
        beats = c > cap + margin and i <= inn
        ok &= not beats
        lines.append(f"- {sc} {m}: capture {c:.1%} vs {cap:.1%}, innocent accounts {i:.1f} vs "
                     f"{inn:.1f}: {'BEATS the default' if beats else 'does not beat'}")  # fmt: skip
    verdict = "re-validated" if ok else "NOT re-validated: reported to the owner, nothing changed"
    return [f"**Pass rule (pre-registered): defaults {verdict}.**", "", *lines]


def main() -> None:
    """Every seed in `evaluation.seeds`; writes report.md and metrics.json.

    `--fresh`: the pre-registered re-validation on `revalidation.seeds`, written to
    `outputs/tracing/fresh_seeds/` with the pass rule (ADR-046 item 2).
    """
    settings = Settings()
    p = load_tracing_params()
    cfg = load_yaml(CONFIG)
    fresh = "--fresh" in sys.argv
    seeds = cfg["revalidation"]["seeds"] if fresh else cfg["evaluation"]["seeds"]
    runs = [run_seed(settings, p, int(s)) for s in seeds]
    folder = Path(settings.output_dir) / "tracing" / ("fresh_seeds" if fresh else "")
    folder.mkdir(parents=True, exist_ok=True)
    text = report(runs, p)
    if fresh:
        text = text.replace(
            "The default floor was picked on these same simulated seeds (ADR-038).",
            "Fresh seeds: the defaults were picked on seeds 42-46, not these (ADR-046).",
        )
        rule = revalidate(runs, p, float(cfg["revalidation"]["capture_margin"]))
        text += "\n## Re-validation on fresh seeds (ADR-046)\n\n" + "\n".join(rule) + "\n"
    (folder / "report.md").write_text(text)
    metrics = {str(r["seed"]): r["results"] for r in runs}
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print((folder / "report.md").read_text())


if __name__ == "__main__":
    main()
