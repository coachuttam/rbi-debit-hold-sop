"""GNN in IBM-track fusion (Step 8a, ADR-044): `python -m mule_sop.detection.gnn_eval`.

The GNN account scores come from Project 4's PNA source model on HI-Small's held-out test
period only, each score date with an as-of graph (no trained-on payment, no look-ahead).
They exist for the IBM-track test score dates 2022-09-10 and 09-11, not for train dates, so
the GNN cannot enter the fusion logistic regression (fitted on train dates). Instead:

    with GNN = logit(fused) + w * z,   z = logit(GNN score) standardised per score date

with one weight w chosen on tuning seeds (mean recall at the tuning budget; ties go to the
smaller w) and results reported on held-out test seeds, with and without GNN, on the same
rows: test rows on the GNN score dates. Rows without a GNN score get z = 0. The IBM
samples of different seeds come from one file, so their accounts overlap; the overlap is
reported, and so is the share of test mules that had laundering payments in the GNN's
training days (labels the GNN saw, on other payments).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.config import Settings
from mule_sop.detection.evaluate import evaluate
from mule_sop.detection.params import GnnFusionSettings, load_detection_params
from mule_sop.detection.run import prepare_seed
from mule_sop.schemas import Label

GNN_TRAIN_END = pd.Timestamp("2022-09-07")  # Multi-GNN HI-Small train days 0-5 (ADR-044)
METRICS = ("recall", "precision")
EPS = 1e-6


def logit(p: np.ndarray) -> np.ndarray:
    q = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.asarray(np.log(q / (1 - q)))


def gnn_z(rows: pd.DataFrame, gnn: pd.DataFrame, column: str) -> tuple[np.ndarray, float]:
    """z-scored logit GNN score per row (within its score date), 0 where missing; coverage."""
    keyed = gnn.set_index(["account_id", "score_date"])[column]
    idx = pd.MultiIndex.from_frame(rows[["account_id", "score_date"]])
    raw = pd.Series(keyed.reindex(idx).to_numpy(), index=rows.index, dtype=float)
    g = pd.Series(np.where(raw.notna(), logit(raw.fillna(0.5).to_numpy()), np.nan), rows.index)
    by_date = g.groupby(rows["score_date"])
    z = (g - by_date.transform("mean")) / by_date.transform("std").replace(0, np.nan)
    return z.fillna(0.0).to_numpy(), float(raw.notna().mean())


def score_with(rows: pd.DataFrame, z: np.ndarray, weight: float) -> pd.DataFrame:
    """Rows with `score` = logit(fused) + weight * z."""
    return rows.assign(score=logit(rows["fused_score"].to_numpy()) + weight * z)


def metrics_at(rows: pd.DataFrame, first_credit: pd.Series, budget: float) -> dict[str, float]:
    m = evaluate(rows, "score", budget, first_credit)
    return {k: m[k] for k in (*METRICS, "mules", "flagged_accounts")}


def choose_weight(
    tuning: list[tuple[pd.DataFrame, np.ndarray, pd.Series]], s: GnnFusionSettings
) -> tuple[float, dict[float, float]]:
    """Weight with the best mean tuning recall at the tuning budget (ties: smaller weight)."""
    mean_recall = {
        w: float(
            np.mean(
                [
                    metrics_at(score_with(r, z, w), fc, s.tune_budget)["recall"]
                    for r, z, fc in tuning
                ]
            )
        )
        for w in sorted(s.weight_grid)
    }
    best = max(mean_recall.values())
    return min(w for w, v in mean_recall.items() if v == best), mean_recall


def laundering_before(raw_csv: Path, end: pd.Timestamp) -> set[str]:
    """Accounts on either end of a laundering payment before `end` (GNN training labels)."""
    names = ["ts", "fb", "fa", "tb", "ta", "y"]
    kept = []
    reader = pd.read_csv(
        raw_csv, usecols=[0, 1, 2, 3, 4, 10], names=names, header=0, dtype=str, chunksize=500_000
    )
    for chunk in reader:  # laundering rows are few; never hold the whole file
        chunk = chunk[chunk["y"] == "1"]
        kept.append(chunk[pd.to_datetime(chunk["ts"], format="%Y/%m/%d %H:%M") < end])
    frame = pd.concat(kept)
    return set(frame["fb"] + "/" + frame["fa"]) | set(frame["tb"] + "/" + frame["ta"])


def _mules(rows: pd.DataFrame) -> set[str]:
    return set(rows.loc[rows["label"] == Label.MULE.value, "account_id"])


def overlap(
    by_seed: dict[int, pd.DataFrame], s: GnnFusionSettings, seen: set[str]
) -> dict[str, Any]:
    """Share of each test seed's accounts / mules also in any tuning seed's rows."""
    tune_accts = set().union(*(set(by_seed[t]["account_id"]) for t in s.tuning_seeds))
    tune_mules = set().union(*(_mules(by_seed[t]) for t in s.tuning_seeds))
    out: dict[str, Any] = {}
    for seed in s.test_seeds:
        accts, mules = set(by_seed[seed]["account_id"]), _mules(by_seed[seed])
        out[str(seed)] = {
            "accounts": len(accts),
            "accounts_in_tuning_seeds": round(len(accts & tune_accts) / max(len(accts), 1), 3),
            "mules": len(mules),
            "mules_in_tuning_seeds": round(len(mules & tune_mules) / max(len(mules), 1), 3),
            "mules_with_gnn_training_labels": round(len(mules & seen) / max(len(mules), 1), 3),
        }
    return out


def _mean_sd(values: list[float]) -> str:
    v = [x for x in values if not np.isnan(x)]
    if not v:
        return "-"
    return f"{np.mean(v):.3f} ± {np.std(v, ddof=1):.3f}" if len(v) > 1 else f"{v[0]:.3f}"


def report(result: dict[str, Any], s: GnnFusionSettings, budgets: list[float]) -> str:
    lines = [
        "# GNN in IBM-track fusion (Step 8a, ADR-044)",
        "",
        f"Rows: IBM-track test rows on the GNN score dates {', '.join(result['dates'])} "
        "(mules subsampled as in the main report). With GNN = logit(fused) + w·z(logit GNN). "
        "These 'without GNN' numbers cover these two dates only and differ from the main report.",
        "",
        f"**Weight chosen on tuning seeds {s.tuning_seeds}: w = {result['weight']:g}** "
        f"(mean recall at {s.tune_budget:.1%} per w: "
        + ", ".join(f"{w:g}: {v:.3f}" for w, v in result["tuning_curve"].items())
        + ")",
        "",
        f"## Held-out test seeds {s.test_seeds}: mean ± sd",
        "",
        "| Budget | Recall without | Recall with | Precision without | Precision with |",
        "| --- | --- | --- | --- | --- |",
    ]
    test = result["test"]
    for b in budgets:
        cells = []
        for metric in METRICS:
            for arm in ("without", "with"):
                cells.append(_mean_sd([test[str(sd)][arm][str(b)][metric] for sd in s.test_seeds]))
        lines.append(f"| {b:.1%} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    lines += ["", "Per test seed (mules on these dates; GNN coverage of rows):", ""]
    for sd in s.test_seeds:
        t = test[str(sd)]
        per = "; ".join(
            f"{b:.1%} "
            + ", ".join(
                f"{m} {t['without'][str(b)][m]:.3f} -> {t['with'][str(b)][m]:.3f}" for m in METRICS
            )
            for b in budgets
        )
        lines.append(f"- seed {sd}: mules {t['mules']:.0f}, coverage {t['coverage']:.3f}; {per}")
    lines += ["", "## Seed overlap and GNN training labels", ""]
    lines.append(
        "| Test seed | Accounts | in tuning seeds | Mules | in tuning seeds "
        "| had GNN training labels |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for sd, o in result["overlap"].items():
        lines.append(
            f"| {sd} | {o['accounts']:,} | {o['accounts_in_tuning_seeds']:.1%} | {o['mules']} | "
            f"{o['mules_in_tuning_seeds']:.1%} | {o['mules_with_gnn_training_labels']:.1%} |"
        )
    lines += [
        "",
        "'had GNN training labels': the mule was an end of a laundering payment in the GNN's "
        "training days (09-01..09-06). The scored payments themselves are all from the test "
        "period; this measures account-level familiarity, not edge leakage.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    settings = Settings()
    det = load_detection_params()
    s = det.gnn_fusion
    gnn = pd.read_parquet(Path(settings.output_dir) / s.scores_file)
    dates = sorted(gnn["score_date"].unique())
    runs: dict[int, tuple[pd.DataFrame, np.ndarray, pd.Series, float]] = {}
    for seed in [*s.tuning_seeds, *s.test_seeds]:
        r = prepare_seed(settings, seed, "ibm")
        rows = r.evaluated[r.evaluated["score_date"].isin(dates)].copy()
        z, coverage = gnn_z(rows, gnn, s.column)
        runs[seed] = (rows, z, r.first_credit, coverage)
        print(f"seed {seed}: {len(rows)} rows, {len(_mules(rows))} mules, coverage {coverage:.3f}")
    weight, curve = choose_weight([runs[t][:3] for t in s.tuning_seeds], s)
    budgets = det.evaluation.budgets
    test: dict[str, Any] = {}
    for seed in s.test_seeds:
        rows, z, fc, coverage = runs[seed]
        test[str(seed)] = {
            "coverage": coverage,
            "mules": float(len(_mules(rows))),
            **{
                arm: {str(b): metrics_at(score_with(rows, z, w), fc, b) for b in budgets}
                for arm, w in (("without", 0.0), ("with", weight))
            },
        }
    seen = laundering_before(settings.local_ibm_csv, GNN_TRAIN_END)
    result = {
        "dates": [pd.Timestamp(d).strftime("%Y-%m-%d") for d in dates],
        "weight": weight,
        "tuning_curve": curve,
        "test": test,
        "overlap": overlap({k: v[0] for k, v in runs.items()}, s, seen),
    }
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gnn_metrics.json").write_text(json.dumps(result, indent=1, default=str))
    (folder / "gnn_report.md").write_text(report(result, s, budgets))
    print((folder / "gnn_report.md").read_text())


if __name__ == "__main__":
    main()
