"""Train and evaluate detection (A + B) on the laptop sample: `python -m mule_sop.detection.run`.

Graph-aware HI-Small sample -> simulator -> daily panel -> time + group split ->
behaviour model (out-of-fold scores for fusion) -> fusion -> evaluation against the
rules-only baseline. Writes `$OUTPUT_DIR/detection/report.md` and `metrics.json`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.config import LOCAL_ROW_LIMIT, Settings
from mule_sop.detection import behaviour
from mule_sop.detection.dataset import assign_split, build_panel, feature_columns, score_dates
from mule_sop.detection.evaluate import GROUPS, evaluate, rules_score
from mule_sop.detection.fusion import fit_fusion, fuse, fused_reasons, pushes, risk_score
from mule_sop.detection.leakage import is_simulated, provenance_probe
from mule_sop.detection.params import DetectionParams, load_detection_params
from mule_sop.detection.reused import detector_columns, transaction_features
from mule_sop.detection.txn_detector import (
    account_scores_at,
    fit_detector,
    score_transactions,
    training_rows,
)
from mule_sop.simulator.ibm import load_ibm_sample
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import data_span_days, simulate

METHODS = {"rules": "rules_score", "behaviour": "behaviour_score", "fused": "fused_score"}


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
    panel: pd.DataFrame, per_txn: pd.DataFrame, dates: list[pd.Timestamp], det: DetectionParams
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit aml-pipeline's detector (ADR-030) and add per-account max/mean scores to the panel."""
    s = det.transaction_detector
    excluded = set(panel.loc[panel["test_group"] | panel["fusion_fold"], "account_id"])
    rows = training_rows(per_txn, dates[det.split.train_days], excluded)
    columns = detector_columns(per_txn, det.reused)
    detector = fit_detector(per_txn, rows, columns, s)
    scored = score_transactions(detector, per_txn, columns)
    parts = []
    for day in dates:
        part = panel[panel["score_date"] == day]
        ids = pd.Index(part["account_id"])
        found = account_scores_at(scored, ids, day, s.window_days)
        parts.append(part.join(found, on="account_id"))
    info = {
        "detector rows": int(rows.sum()),
        "detector laundering rows": int(per_txn.loc[rows, "is_laundering"].sum()),
    }
    return pd.concat(parts).sort_index(), info


def score_panel(panel: pd.DataFrame, det: DetectionParams) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit on train rows, score test rows with all three methods."""
    cols = feature_columns(panel)
    train = panel[panel["split"] == "train"].reset_index(drop=True)
    test = panel[panel["split"] == "test"].reset_index(drop=True)
    y = train["is_mule"].to_numpy()
    oof = behaviour.out_of_fold(train[cols], y, train["group"], det.behaviour, det.seed)
    model = behaviour.train(train[cols], y, det.behaviour, det.seed)
    fold = train["fusion_fold"].to_numpy()
    fusion = fit_fusion(_components(train, oof)[fold], y[fold], det.fusion, det.seed)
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


def report(runs: list[dict[str, Any]], det: DetectionParams) -> str:
    """Markdown report over seeds: headline first, then counts, budgets, fairness, examples."""
    b0, budgets = det.evaluation.default_budget, det.evaluation.budgets
    at_b0 = [(m, b0) for m in METHODS]
    seeds = [r["seed"] for r in runs]
    lines = [
        "# Detection evaluation (laptop sample, synthetic data)",
        "",
        f"Seeds {seeds}; cells are mean ± sd over seeds. Test split only "
        "(later dates, test groups).",
        "",
        f"## Headline: median days from first credit to flag ({b0:.1%} of active accounts/day)",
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
    lines += ["", f"## Flags and absolute counts ({b0:.1%})", ""]
    sizes = {g: _cell([r["results"]["fused"][b0][f"accounts_{g}"] for r in runs]) for g in GROUPS}
    lines += _table(
        runs,
        [
            ("flags per day", "flags_per_day", False),
            ("active accounts per day", "active_per_day", False),
            ("active mule accounts per day", "active_mules_per_day", False),
            ("mule share of active accounts", "mule_share_of_active", True),
            ("flagged accounts (distinct)", "flagged_accounts", False),
        ]
        + [(f"flagged {g} (of {sizes[g]})", f"flagged_{g}", False) for g in GROUPS],
        at_b0,
    )
    r0 = runs[0]["results"]["fused"][b0]
    lines += [
        "",
        f"Why normal false positives can be near zero: a test day has about "
        f"{r0['active_mules_per_day']:.0f} active mule accounts but only "
        f"{r0['flags_per_day']:.0f} flags ({b0:.1%} of {r0['active_per_day']:.0f} active), so a "
        f"good ranking spends the whole budget on mules. Mules are "
        f"{r0['mule_share_of_active']:.1%} of active accounts here, far above any real bank; "
        "precision at this budget mostly reflects that prevalence (seed "
        f"{seeds[0]}).",
        "",
        "## By budget",
        "",
    ]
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
    lines += ["", f"## Look-alike false-positive rate by occupation and age ({b0:.1%})", ""]
    lines += _table(runs, [(o, f"fp_lookalike_{o}", True) for o in occupations], at_b0)
    aucs = [r["probe"]["auc"] for r in runs]
    lines += [
        "",
        "## Leakage probe: simulated vs IBM accounts",
        "",
        'LightGBM predicting "simulated account" from the model inputs (behaviour features +',
        "profile score) on genuine accounts only; out-of-fold AUC, GroupKFold by account.",
        "0.5 = no provenance cue.",
        "",
        f"- AUC: {_cell(aucs)}; simulated share of probe rows: "
        f"{_cell([r['probe']['simulated_share'] for r in runs], pct=True)}",
        f"- top probe features (seed {seeds[0]}, gain share): {runs[0]['probe']['top_features']}",
    ]
    lines += [
        "",
        f"## Simulated accounts only ({b0:.1%} of active simulated accounts/day)",
        "",
        "Same models, ranked only among simulated accounts (synthetic mules vs synthetic",
        "look-alikes and synthetic normals), so the provenance cue above cannot help.",
        "",
    ]
    lines += _table(
        runs,
        [
            ("median days first credit to flag", "median_days_first_credit_to_flag", False),
            ("recall, fast", "recall_fast", True),
            ("recall, slow_drain (held out)", "recall_slow_drain", True),
            ("precision", "precision", True),
            ("flags per day", "flags_per_day", False),
            ("active mule accounts per day", "active_mules_per_day", False),
            ("FP rate, look-alikes", "fp_rate_lookalike", True),
            ("FP rate, synthetic normal", "fp_rate_normal", True),
        ],
        at_b0,
        source="results_simulated",
    )
    lines += ["", f"## Example fused scores and reasons (seed {seeds[0]})", ""]
    for e in runs[0]["examples"]:
        lines.append(
            f"- **{e['label']}** ({e['variant'] or e['occupation']}), score {e['score']:.2f}:"
        )
        lines += [f"  - {r}" for r in e["reasons"]] or ["  - (no raising reason)"]
    lines += ["", "## Run details per seed", ""]
    lines += [
        f"- seed {r['seed']}: " + "; ".join(f"{k} {v}" for k, v in r["counts"].items())
        for r in runs
    ]
    return "\n".join(lines) + "\n"


def run_seed(settings: Settings, seed: int) -> dict[str, Any]:
    """Sample, simulate, build the panel, fit and evaluate with one seed everywhere."""
    t0 = time.time()
    sim_params = load_params(settings.simulator_file).model_copy(update={"seed": seed})
    det = load_detection_params().model_copy(update={"seed": seed})
    base = load_ibm_sample(settings, sim_params.base.sample, seed)
    sim = simulate(base, sim_params)
    if len(sim.transactions) > LOCAL_ROW_LIMIT:
        raise ValueError(f"{len(sim.transactions)} rows exceed the laptop limit {LOCAL_ROW_LIMIT}")
    start = pd.Timestamp(base["ts"].min()).normalize()
    dates = score_dates(start, data_span_days(base, start))
    per_txn = transaction_features(sim.transactions, det.reused)
    panel = build_panel(sim.transactions, sim.accounts, sim.labels, dates, det, per_txn)
    fusion_share = det.transaction_detector.fusion_share
    panel = assign_split(panel, dates, det.split, det.seed, fusion_share)
    panel, detector_info = add_transaction_scores(panel, per_txn, dates, det)
    test, extras = score_panel(panel, det)
    first_credit = sim.transactions.groupby("to_acct")["ts"].min()
    results = {
        m: {b: evaluate(test, col, b, first_credit) for b in det.evaluation.budgets}
        for m, col in METHODS.items()
    }
    simulated = test[is_simulated(test["account_id"]) == 1]  # provenance cannot help here
    results_simulated = {
        m: {b: evaluate(simulated, col, b, first_credit) for b in det.evaluation.budgets}
        for m, col in METHODS.items()
    }
    train = panel[panel["split"] == "train"]
    coef = extras["fusion"].named_steps["lr"].coef_[0]
    counts = {
        "rows": len(sim.transactions),
        "IBM rows": len(base),
        "train rows": len(train),
        "train mule accounts": train.loc[train["is_mule"] == 1, "account_id"].nunique(),
        "test rows": len(test),
        "features": len(extras["cols"]),
        **detector_info,
        "fusion coef": dict(zip(det.fusion.enabled(), np.round(coef, 2).tolist(), strict=True)),
        "seconds": round(time.time() - t0),
    }
    return {
        "seed": seed,
        "results": results,
        "results_simulated": results_simulated,
        "counts": counts,
        "examples": examples(test, extras, det),
        "probe": provenance_probe(
            panel, [*extras["cols"], "profile_score", "transaction_max", "transaction_mean"], seed
        ),
    }


def main() -> None:
    """Run every seed in `evaluation.seeds` and write the report and per-seed metrics."""
    settings = Settings()
    det = load_detection_params()
    runs = [run_seed(settings, seed) for seed in det.evaluation.seeds]
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(report(runs, det))
    metrics = {
        str(r["seed"]): {
            m: {str(b): v for b, v in by_b.items()} for m, by_b in r["results"].items()
        }
        for r in runs
    }
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print((folder / "report.md").read_text())


if __name__ == "__main__":
    main()
