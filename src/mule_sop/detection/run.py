"""Train and evaluate detection (A + B): `python -m mule_sop.detection.run`.

Two tracks, so provenance cannot help (ADR-033):

- simulated: synthetic mules, look-alikes and ~20k synthetic normals; no IBM rows;
- ibm: IBM laundering mules on the HI-Small sample; nothing injected.

Per track and seed: simulate -> daily panel -> time + group split -> behaviour model
(out-of-fold for fusion) -> aml-pipeline transaction detector (time-only split) ->
fusion -> test mules subsampled to ~0.2% of active rows -> evaluation against the
rules-only baseline. Writes `$OUTPUT_DIR/detection/report.md` and `metrics.json`.
Detection is frozen for the demo after this run (ADR-034).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.config import LOCAL_ROW_LIMIT, Settings
from mule_sop.detection import behaviour
from mule_sop.detection.dataset import assign_split, build_panel, feature_columns, score_dates
from mule_sop.detection.evaluate import GROUPS, evaluate, rules_score, subsample_mules
from mule_sop.detection.fusion import fit_fusion, fuse, fused_reasons, pushes, risk_score
from mule_sop.detection.leakage import construction_probe, provenance_probe
from mule_sop.detection.params import DetectionParams, load_detection_params
from mule_sop.detection.reused import detector_columns, transaction_features
from mule_sop.detection.txn_detector import (
    account_scores_at,
    fit_detector,
    score_transactions,
    training_rows,
)
from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.ibm import load_ibm_sample
from mule_sop.simulator.params import SimulatorParams, load_params
from mule_sop.simulator.run import data_span_days, simulate

METHODS = {"rules": "rules_score", "behaviour": "behaviour_score", "fused": "fused_score"}
TRACKS = ("simulated", "ibm")


def _components(rows: pd.DataFrame, behaviour_score: np.ndarray) -> pd.DataFrame:
    """Fusion inputs for these rows (disabled ones are ignored by fusion)."""
    return pd.DataFrame(
        {
            "behaviour": behaviour_score,
            "profile": rows["profile_score"].to_numpy(),
            "transaction_max": rows["transaction_max"].to_numpy(),
            "transaction_mean": rows["transaction_mean"].to_numpy(),
        },
        index=rows.index,
    )


def add_transaction_scores(
    panel: pd.DataFrame,
    per_txn: pd.DataFrame,
    dates: list[pd.Timestamp],
    cutoff: pd.Timestamp,
    det: DetectionParams,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit the detector before `cutoff` (time-only) and add out-of-time account scores."""
    s = det.transaction_detector
    rows = training_rows(per_txn, cutoff)
    columns = detector_columns(per_txn, det.reused)
    detector = fit_detector(per_txn, rows, columns, s)
    scored = score_transactions(detector, per_txn, columns)
    parts = []
    for day in dates:
        part = panel[panel["score_date"] == day]
        found = account_scores_at(scored, pd.Index(part["account_id"]), day, s.window_days, cutoff)
        parts.append(part.join(found, on="account_id"))
    trained = set(per_txn.loc[rows, "from_acct"]) | set(per_txn.loc[rows, "to_acct"])
    test = panel[panel["split"] == "test"]
    test_accounts = set(test["account_id"])
    test_mules = set(test.loc[test["is_mule"] == 1, "account_id"])
    info = {
        "detector rows": int(rows.sum()),
        "detector laundering rows": int(per_txn.loc[rows, "is_laundering"].sum()),
        "test accounts in detector training txns": round(
            len(test_accounts & trained) / max(len(test_accounts), 1), 3
        ),
        "test mules in detector training txns": round(
            len(test_mules & trained) / max(len(test_mules), 1), 3
        ),
    }
    return pd.concat(parts).sort_index(), info


def score_panel(
    panel: pd.DataFrame, cutoff: pd.Timestamp, det: DetectionParams
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit on train rows, score test rows; fusion fits on train dates after the cutoff."""
    cols = feature_columns(panel)
    train = panel[panel["split"] == "train"].reset_index(drop=True)
    test = panel[panel["split"] == "test"].reset_index(drop=True)
    y = train["is_mule"].to_numpy()
    oof = behaviour.out_of_fold(train[cols], y, train["group"], det.behaviour, det.seed)
    model = behaviour.train(train[cols], y, det.behaviour, det.seed)
    late = (train["score_date"] > cutoff).to_numpy()
    fusion = fit_fusion(_components(train, oof)[late], y[late], det.fusion, det.seed)
    test["behaviour_score"] = behaviour.logit(model, test[cols])
    inputs = _components(test, test["behaviour_score"].to_numpy())
    test["fused_score"] = fuse(fusion, inputs, det.fusion)
    test["rules_score"] = rules_score(test, det.rules)
    extras = {"model": model, "fusion": fusion, "cols": cols, "inputs": inputs}
    return test, extras


def examples(
    test: pd.DataFrame, extras: dict[str, Any], det: DetectionParams, n: int = 3
) -> list[dict[str, Any]]:
    """Fused score and top reasons for the highest-scored test mules and look-alikes."""
    out = []
    kinds = {
        "mule": test["label"] == "mule",
        "IBM mule": test["variant"] == "ibm",
        "genuine_lookalike": test["label"] == "genuine_lookalike",
    }
    for label, mask in kinds.items():
        rows = test[mask].sort_values("fused_score", ascending=False)
        rows = rows.drop_duplicates("account_id").head(n)
        if rows.empty:
            continue
        shap = behaviour.contributions(extras["model"], rows[extras["cols"]])
        push = pushes(extras["fusion"], extras["inputs"].loc[rows.index], det.fusion)
        for i in rows.index:
            row: dict[str, Any] = rows.loc[i].to_dict()
            b = behaviour.top_reasons(shap.loc[i], rows.loc[i], det.behaviour.top_reasons)
            days = det.transaction_detector.window_days
            txn = {
                "transaction_max": "aml-pipeline's transaction model scored this account's "
                f"riskiest payment in the last {days:g} days at {row['transaction_max']:.2f}"
            }
            reasons = fused_reasons(
                push.loc[i], b, row["profile_reason"], det.fusion.top_reasons, txn
            )
            components: dict[str, float | None] = {k: float(v) for k, v in push.loc[i].items()}
            score = risk_score(
                str(row["account_id"]),
                float(row["fused_score"]),
                components | {"gnn": None},
                reasons,
            )
            out.append(
                {"label": label, "variant": row["variant"], "occupation": row["occupation"],
                 **score.model_dump()}
            )  # fmt: skip
    return out


def _cell(values: list[float], pct: bool = False) -> str:
    """Mean ± sd over seeds ("-" when undefined)."""
    v = np.array([x for x in values if x == x], dtype=float)
    if not len(v):
        return "-"
    scale, unit = (100.0, "%") if pct else (1.0, "")

    def num(x: float) -> str:
        return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:.3g}"

    if len(v) == 1:
        return f"{num(v[0] * scale)}{unit}"
    return f"{num(v.mean() * scale)} ± {num(v.std(ddof=1) * scale)}{unit}"


def _table(
    runs: list[dict[str, Any]],
    rows: list[tuple[str, str, bool]],
    cols: list[tuple[str, float]],
    source: str = "results",
) -> list[str]:
    """Markdown table: one row per (label, metric, pct), one column per (method, budget)."""
    head = [m if len({b for _, b in cols}) == 1 else f"{m} @{b:.1%}" for m, b in cols]
    lines = ["| | " + " | ".join(head) + " |", "|---" * (len(cols) + 1) + "|"]
    for label, key, pct in rows:
        cells = [_cell([r[source][m][b].get(key, np.nan) for r in runs], pct) for m, b in cols]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return lines


def track_section(runs: list[dict[str, Any]], det: DetectionParams, track: str) -> list[str]:
    """One track's tables: headline, counts, budgets, fairness, probes, examples."""
    b0, budgets = det.evaluation.default_budget, det.evaluation.budgets
    at_b0 = [(m, b0) for m in METHODS]
    title = {"simulated": "All-simulated track", "ibm": "IBM-only track"}[track]
    lines = [
        f"## {title}",
        "",
        f"### Headline: median days from first credit to flag ({b0:.1%})",
        "",
    ]
    lines += _table(
        runs,
        [
            ("all mules flagged", "median_days_first_credit_to_flag", False),
            ("fast", "median_days_first_credit_to_flag_fast", False),
            ("slow_drain (held out)", "median_days_first_credit_to_flag_slow_drain", False),
            ("IBM laundering", "median_days_first_credit_to_flag_ibm", False),
            ("recall (all mules)", "recall", True),
            ("precision (flagged accounts that are mules)", "precision", True),
        ],
        at_b0,
    )
    sizes = {g: _cell([r["results"]["fused"][b0][f"accounts_{g}"] for r in runs]) for g in GROUPS}
    present = [g for g in GROUPS if sizes[g] not in ("0", "0 ± 0")]
    lines += ["", f"### Flags and absolute counts ({b0:.1%})", ""]
    lines += _table(
        runs,
        [
            ("flags per day", "flags_per_day", False),
            ("active accounts per day", "active_per_day", False),
            ("active mule accounts per day (after subsampling)", "active_mules_per_day", False),
            ("mule share of active rows", "mule_share_of_active", True),
            ("flagged accounts (distinct)", "flagged_accounts", False),
        ]
        + [(f"flagged {g} (of {sizes[g]})", f"flagged_{g}", False) for g in present],
        at_b0,
    )
    lines += ["", "### By budget", ""]
    lines += _table(
        runs,
        [
            ("recall, all mules", "recall", True),
            ("recall, fast", "recall_fast", True),
            ("recall, slow_drain (held out)", "recall_slow_drain", True),
            ("recall, IBM laundering", "recall_ibm", True),
            ("precision", "precision", True),
            ("FP rate, look-alikes", "fp_rate_lookalike", True),
            ("FP rate, normal", "fp_rate_normal", True),
        ],
        [(m, b) for m in METHODS for b in budgets],
    )
    occupations = sorted(
        {k[len("fp_lookalike_") :] for r in runs for k in r["results"]["fused"][b0]
         if k.startswith("fp_lookalike_")}
    )  # fmt: skip
    if occupations:
        lines += ["", f"### Look-alike false-positive rate by occupation and age ({b0:.1%})", ""]
        lines += _table(runs, [(o, f"fp_lookalike_{o}", True) for o in occupations], at_b0)
    seed0 = runs[0]["seed"]
    lines += [
        "",
        "### Leakage probes",
        "",
        f"- construction probe (mule from account age / days to first credit only, "
        f"planted by the simulator): AUC {_cell([r['construction']['auc'] for r in runs])}; "
        f"top (seed {seed0}): {runs[0]['construction']['top_features']}",
    ]
    if track == "simulated":
        lines.append(
            "- provenance probe (simulated vs IBM): not applicable, every account is simulated"
        )
    overlap = _cell([r["counts"]["test accounts in detector training txns"] for r in runs], True)
    overlap_mules = _cell([r["counts"]["test mules in detector training txns"] for r in runs], True)
    lines += [
        f"- detector account overlap: test accounts with transactions in the detector's "
        f"training period {overlap}; test mules {overlap_mules} "
        "(their account scores still use only post-cutoff transactions)",
        "",
        f"### Example fused scores and reasons (seed {seed0})",
        "",
    ]
    for e in runs[0]["examples"]:
        lines.append(
            f"- **{e['label']}** ({e['variant'] or e['occupation']}), score {e['score']:.2f}:"
        )
        lines += [f"  - {r}" for r in e["reasons"]] or ["  - (no raising reason)"]
    lines += ["", "### Run details per seed", ""]
    lines += [
        f"- seed {r['seed']}: " + "; ".join(f"{k} {v}" for k, v in r["counts"].items())
        for r in runs
    ]
    return lines


CAVEATS = [
    "Synthetic data only; one 10-day window (HI-Small span); results show the method, not "
    "field performance.",
    "Tracks are separate on purpose: on a mixed background the model inputs told simulated "
    "from IBM accounts with AUC 0.996 (ADR-031), so mixed results were not trusted.",
    "Test mules are subsampled to ~0.2% of active rows (below the 0.5% budget), so the budget "
    "is not filled by mules alone; real prevalence is lower still.",
    "Synthetic mules follow the simulator's own assumptions (quiet period, fan-in, drain); the "
    "construction probe shows how much planted timing alone gives.",
    "The transaction detector uses a time-only split: some test accounts also transacted in "
    "its training period (overlap reported), but their scores use only later transactions.",
    "GNN off in fusion (ADR-023); onboarding (BAF) off; no external score.",
    "Simulated-track recall is unstable across seeds: training sees only ~70-170 mule "
    "accounts, and seed 43 (69) drops behaviour recall to 30% and fused to 11% while the "
    "other seeds reach 100%. Read the spread, not the mean.",
    "Planted timing alone separates simulated mules (construction probe AUC 0.97, mostly days "
    "to first big credit), so simulated-track recall largely measures recovery of the "
    "simulator's quiet-period assumption.",
    "In the simulated track the transaction detector learns simulated laundering transactions; "
    "fused look-alike false positives (5.2% at 0.5%) are above rules (1.1%).",
    "IBM track: precision is low (about 6% fused at 0.5%) at 0.2% prevalence; IBM laundering "
    "typologies are not a mule lifecycle.",
    "Detection is frozen after this run (ADR-034); no tuning on these test numbers.",
]


def report(by_track: dict[str, list[dict[str, Any]]], det: DetectionParams) -> str:
    """Markdown report: caveats, then one section per track (mean ± sd over seeds)."""
    seeds = [r["seed"] for r in next(iter(by_track.values()))]
    lines = [
        "# Detection evaluation (laptop sample, synthetic data)",
        "",
        f"Seeds {seeds}; cells are mean ± sd over seeds; test split only (later dates, test "
        "groups), test mules subsampled to ~"
        f"{det.evaluation.test_mule_share:.1%} of active rows.",
        "",
        "## Caveats",
        "",
        *[f"- {c}" for c in CAVEATS],
        "",
    ]
    for track, runs in by_track.items():
        lines += track_section(runs, det, track) + [""]
    return "\n".join(lines)


def _track_inputs(
    settings: Settings, det: DetectionParams, track: str, seed: int
) -> tuple[pd.DataFrame, SimulatorParams, pd.Timestamp, float]:
    """Base transactions, simulator settings, start and span for one track."""
    params = load_params(settings.simulator_file).model_copy(update={"seed": seed}, deep=True)
    if track == "simulated":
        base = pd.DataFrame(columns=TXN_COLUMNS)
        return (
            base,
            params,
            pd.Timestamp(det.tracks.simulated.start),
            det.tracks.simulated.span_days,
        )
    params.mules.n_rings = 0
    for kind in (params.lookalikes.students, params.lookalikes.merchants, params.lookalikes.salary):
        kind.count = 0
    params.noise.dormant_then_active.count = 0
    params.noise.synthetic_normals.count = 0
    sample = params.base.sample.model_copy(update={"max_rows": det.tracks.ibm.max_rows})
    base = load_ibm_sample(settings, sample, seed)
    start = pd.Timestamp(base["ts"].min()).normalize()
    return base, params, start, data_span_days(base, start)


def _mules(rows: pd.DataFrame) -> int:
    return int(rows.loc[rows["is_mule"] == 1, "account_id"].nunique())


@dataclass
class SeedRun:
    """One track and seed up to the scored, subsampled test panel."""

    det: DetectionParams
    sim: Any
    panel: pd.DataFrame
    test: pd.DataFrame
    extras: dict[str, Any]
    evaluated: pd.DataFrame
    first_credit: pd.Series
    detector_info: dict[str, Any]


def prepare_seed(settings: Settings, seed: int, track: str) -> SeedRun:
    """Sample, simulator, split, models and mule subsampling for one track and seed."""
    det = load_detection_params().model_copy(update={"seed": seed})
    base, sim_params, start, span = _track_inputs(settings, det, track, seed)
    sim = simulate(base, sim_params, start, span)
    if len(sim.transactions) > LOCAL_ROW_LIMIT:
        raise ValueError(f"{len(sim.transactions)} rows exceed the laptop limit {LOCAL_ROW_LIMIT}")
    dates = score_dates(start, span)
    cutoff = start + pd.Timedelta(days=det.transaction_detector.fit_days)
    per_txn = transaction_features(sim.transactions, det.reused)
    panel = build_panel(sim.transactions, sim.accounts, sim.labels, dates, det, per_txn)
    panel = assign_split(panel, dates, det.split, det.seed)
    panel, detector_info = add_transaction_scores(panel, per_txn, dates, cutoff, det)
    test, extras = score_panel(panel, cutoff, det)
    evaluated = subsample_mules(test, det.evaluation.test_mule_share, seed)
    first_credit = sim.transactions.groupby("to_acct")["ts"].min()
    return SeedRun(det, sim, panel, test, extras, evaluated, first_credit, detector_info)


def run_seed(settings: Settings, seed: int, track: str) -> dict[str, Any]:
    """One track, one seed (sample, simulator, split, models and subsampling)."""
    t0 = time.time()
    r = prepare_seed(settings, seed, track)
    det, sim, panel, test, extras = r.det, r.sim, r.panel, r.test, r.extras
    evaluated, first_credit, detector_info = r.evaluated, r.first_credit, r.detector_info
    results = {
        m: {b: evaluate(evaluated, col, b, first_credit) for b in det.evaluation.budgets}
        for m, col in METHODS.items()
    }
    train = panel[panel["split"] == "train"]
    coef = extras["fusion"].named_steps["lr"].coef_[0]
    counts = {
        "rows": len(sim.transactions),
        "train rows": len(train),
        "train mule accounts": train.loc[train["is_mule"] == 1, "account_id"].nunique(),
        "test mule accounts (all / kept)": f"{_mules(test)} / {_mules(evaluated)}",
        "features": len(extras["cols"]),
        **detector_info,
        "fusion coef": dict(zip(det.fusion.enabled(), np.round(coef, 2).tolist(), strict=True)),
        "seconds": round(time.time() - t0),
    }
    probe_cols = [*extras["cols"], "profile_score", "transaction_max", "transaction_mean"]
    return {
        "seed": seed,
        "track": track,
        "results": results,
        "counts": counts,
        "examples": examples(test, extras, det),
        "construction": construction_probe(panel, seed),
        "provenance": provenance_probe(panel, probe_cols, seed),
    }


def main() -> None:
    """Every track and seed; writes the report and per-seed metrics."""
    settings = Settings()
    det = load_detection_params()
    by_track = {t: [run_seed(settings, s, t) for s in det.evaluation.seeds] for t in TRACKS}
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(report(by_track, det))
    metrics = {
        t: {str(r["seed"]): {m: {str(b): v for b, v in per_budget.items()}
                             for m, per_budget in r["results"].items()} for r in runs}
        for t, runs in by_track.items()
    }  # fmt: skip
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print((folder / "report.md").read_text())


if __name__ == "__main__":
    main()
