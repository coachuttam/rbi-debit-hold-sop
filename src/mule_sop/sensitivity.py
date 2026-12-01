"""Sensitivity to simulator assumptions: `python -m mule_sop.sensitivity` (ADR-046 item 3).

One assumption at a time (`configs/sensitivity.yaml`), everything else at the current config,
seeds 42-46. For each level: the world is simulated, every police request is traced with the
default rule (proportional, min_confidence 0.5) and scored in the merged view, and the 90-day
SOP simulation runs (normal staff). Reported per level, mean ± sd over seeds:

- tracing: capture, innocent ₹ held, innocent accounts held (merged per account);
- SOP at day 90: genuine-customer ₹ held, mule ₹ released, median days hold -> release for
  genuine customers who explained.

A result is flagged "assumption-dependent" if, over one assumption's range, its mean moves by
more than `flag.relative_move` of the base value, or the release-days median crosses
`flag.release_days_target`. Reply rates and the continue-order rate do not change the world,
so their tracing results equal the base by construction.
"""

from __future__ import annotations

import copy
import json
import time
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.config import Settings, load_yaml
from mule_sop.simulator.params import SimulatorParams
from mule_sop.tracing.evaluate import MergedHolds, taint_events, true_taint
from mule_sop.tracing.ledger import Ledger
from mule_sop.workflow.simulate import CONFIG as WORKFLOW_CONFIG
from mule_sop.workflow.simulate import build_simulation, metrics, police_feed

CONFIG = Path("configs/sensitivity.yaml")
METRICS = [  # key, label, kind
    ("capture", "tracing capture", "pct"),
    ("innocent_inr_held", "tracing innocent ₹ held", "money"),
    ("innocent_accounts_held", "tracing innocent accounts held", ""),
    ("genuine_held_day90", "genuine-customer ₹ held at day 90", "money"),
    ("mule_released", "mule ₹ released", "money"),
    ("genuine_release_days", "genuine explained: median days to release", ""),
]


def with_value(tree: dict[str, Any], path: list[str], value: Any) -> dict[str, Any]:
    """A deep copy of `tree` with `path` set to `value`."""
    out = copy.deepcopy(tree)
    node = out
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = copy.deepcopy(value)
    return out


def _balance(ledger: Ledger, until: pd.Timestamp, account: str) -> float:
    return ledger.balance_at(account, until)


def tracing_metrics(sim: Any, world: Any, settings: Settings) -> dict[str, float]:
    """Default-rule holds of every police request, merged per account (ADR-046)."""
    events = taint_events(world.taint, world.transactions)
    labels = world.labels.set_index("account_id")["label"]
    txn_of = dict(zip(world.police_requests["request_id"], world.police_requests["txn_id"],
                      strict=True))  # fmt: skip
    merged = MergedHolds()
    for when, request_id, holds in sorted(
        police_feed(world, sim.ledger, settings), key=lambda x: x[0]
    ):
        until = pd.Timestamp(when)
        own = true_taint(events, until, str(txn_of[request_id]))
        balance = partial(_balance, sim.ledger, until)
        merged.add(holds, balance, own, true_taint(events, until))
    return merged.summary(labels)


def run_level(
    settings: Settings, seed: int, sim_tree: dict[str, Any], wf_cfg: dict[str, Any], out: Path
) -> dict[str, float]:
    params = SimulatorParams.model_validate(sim_tree | {"seed": seed})
    sim, world, cfg, _, _ = build_simulation(settings, seed, out, params=params, cfg=wf_cfg)
    traced = tracing_metrics(sim, world, settings)
    sim.run()
    end = datetime.fromisoformat(cfg["start"]) + timedelta(days=cfg["horizon_days"])
    m = metrics(sim, end)
    return {
        "capture": traced["capture"],
        "innocent_inr_held": traced["innocent_inr_held"],
        "innocent_accounts_held": traced["innocent_accounts_held"],
        "genuine_held_day90": float(m["genuine_held_day90"]),
        "mule_released": float(m["inr_by_group"]["mule"]["released"]),
        "genuine_release_days": float(m["genuine_explained_release_days"]),
    }


def flags(levels: dict[str, list[dict[str, float]]], base: str, flag: dict[str, Any]) -> list[str]:
    """Results that move > relative_move of base, or cross the release-days target."""
    out = []
    b = {k: float(np.mean([r[k] for r in levels[base]])) for k, _, _ in METRICS}
    for key, label, _ in METRICS:
        means = [float(np.mean([r[key] for r in runs])) for runs in levels.values()]
        move = max(abs(v - b[key]) for v in means)
        if b[key] != 0 and move > flag["relative_move"] * abs(b[key]):
            out.append(f"{label}: moves up to {move / abs(b[key]):.0%} of its base value")
        elif b[key] == 0 and move > 0 and key != "capture":
            out.append(f"{label}: base 0, moves to {max(means):,.1f}")
        if key == "genuine_release_days":
            target = flag["release_days_target"]
            if any(v > target for v in means) != (b[key] > target):
                out.append(f"{label}: crosses the {target}-day target")
    return out


def _cell(values: list[float], kind: str) -> str:
    scale, unit, prefix = {"pct": (100, "%", ""), "money": (1e-5, "L", "₹")}.get(kind, (1, "", ""))
    v = np.array(values, dtype=float) * scale
    return f"{prefix}{v.mean():,.1f}{unit} ± {v.std(ddof=1) if len(v) > 1 else 0:,.1f}{unit}"


def report(result: dict[str, Any]) -> str:
    lines = [
        "# Sensitivity to simulator assumptions (synthetic data; ADR-046 item 3)",
        "",
        f"One assumption at a time, seeds {result['seeds']}; mean ± sd over seeds. Tracing: "
        "proportional at min_confidence 0.5, merged per account. SOP: 90-day run, normal staff.",
        "",
    ]
    for name, a in result["assumptions"].items():
        cols = list(a["levels"])
        lines += [f"## {name} (`{a['file']}`: {'.'.join(a['path'])})", ""]
        lines += ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        for key, label, kind in METRICS:
            cells = [_cell([r[key] for r in a["levels"][c]], kind) for c in cols]
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
        flagged = a["flags"]
        lines += [
            "",
            "**Assumption-dependent:** " + ("; ".join(flagged) if flagged else "none"),
            "",
        ]
    lines += ["## Runs", "", f"{result['runs']} runs, {result['seconds']} s."]
    return "\n".join(lines) + "\n"


def main() -> None:
    t0 = time.time()
    settings = Settings()
    cfg = load_yaml(CONFIG)
    sim_tree = load_yaml(settings.simulator_file)
    wf_tree = load_yaml(WORKFLOW_CONFIG)
    trees = {"simulator": sim_tree, "workflow": wf_tree}
    out = Path(settings.output_dir) / "sensitivity"
    out.mkdir(parents=True, exist_ok=True)
    seeds = [int(s) for s in cfg["seeds"]]
    base = [run_level(settings, s, sim_tree, wf_tree, out) for s in seeds]
    print("base done", flush=True)
    runs = len(seeds)
    result: dict[str, Any] = {"seeds": seeds, "assumptions": {}}
    for name, a in cfg["assumptions"].items():
        node: Any = trees[a["file"]]
        for key in a["path"]:
            node = node[key]
        levels: dict[str, list[dict[str, float]]] = {}
        for value in a["levels"]:
            tree = with_value(trees[a["file"]], a["path"], value)
            s_tree = tree if a["file"] == "simulator" else sim_tree
            w_tree = tree if a["file"] == "workflow" else wf_tree
            levels[json.dumps(value)] = [run_level(settings, s, s_tree, w_tree, out) for s in seeds]
            runs += len(seeds)
            print(f"{name} {value} done", flush=True)
        label = f"{json.dumps(node)} (base)"
        ordered = {k: levels[k] for k in list(levels)[:1]} | {label: base}
        ordered |= {k: levels[k] for k in list(levels)[1:]}
        result["assumptions"][name] = {
            "file": a["file"], "path": a["path"], "levels": ordered,
            "flags": flags(ordered, label, cfg["flag"]),
        }  # fmt: skip
    result |= {"runs": runs, "seconds": round(time.time() - t0)}
    (out / "metrics.json").write_text(json.dumps(result, indent=1, default=str))
    (out / "report.md").write_text(report(result))
    print((out / "report.md").read_text())


if __name__ == "__main__":
    main()
