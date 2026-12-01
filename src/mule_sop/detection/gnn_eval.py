"""GNN in IBM-track fusion (Step 8a, ADR-044): `python -m mule_sop.detection.gnn_eval`.

`--diagnostic`: separation, complementarity and memorisation checks (report only).
`--powered`: the pre-registered powered evaluation (seeds 44-66, w fixed, bootstrap CI).
`--confirm`: the pre-registered confirmatory test on fresh seeds 67-89: fused without GNN
vs (c) fused + rank-averaged GNN, mean of the two percentile ranks per date (no tuning).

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
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from mule_sop.config import Settings
from mule_sop.detection.evaluate import evaluate, flag
from mule_sop.detection.params import (
    ConfirmSettings,
    GnnFusionSettings,
    PoweredSettings,
    load_detection_params,
)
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


# --- Diagnostic (report only: no tuning, no fusion change) ---------------------------------

SCORES = {"gnn": "gnn_score", "behaviour": "behaviour_score"}


def separation(rows: pd.DataFrame, positive: pd.Series, score: str) -> dict[str, float]:
    """ROC-AUC, PR-AUC, precision@100/@500 of one score; `positive` marks the mules counted.

    Rows that are mules but not `positive` (the other memorisation group) are left out.
    """
    is_mule = rows["label"] == Label.MULE.value
    keep = ~is_mule | positive
    y, x = positive[keep].astype(int).to_numpy(), rows.loc[keep, score].to_numpy()
    order = np.argsort(-x, kind="stable")
    out = {"positives": float(y.sum()), "rows": float(len(y))}
    both = 0 < y.sum() < len(y)
    out["roc_auc"] = float(roc_auc_score(y, x)) if both else np.nan
    out["pr_auc"] = float(average_precision_score(y, x)) if both else np.nan
    for k in (100, 500):
        out[f"precision_at_{k}"] = float(y[order[:k]].mean()) if len(y) else np.nan
    return out


def top_mules(rows: pd.DataFrame, score: str, budget: float) -> set[str]:
    """Mule accounts in the top `budget` of a score on any score date."""
    return _mules(flag(rows, score, budget))


def diagnose(rows: pd.DataFrame, seen: set[str], budget: float = 0.01) -> dict[str, Any]:
    """Separation per score and mule group, rank correlation, top-budget complementarity."""
    is_mule = rows["label"] == Label.MULE.value
    learned = rows["account_id"].isin(seen)
    groups = {
        "all mules": is_mule,
        "mules with GNN training labels": is_mule & learned,
        "mules without": is_mule & ~learned,
    }
    out: dict[str, Any] = {"separation": {}, "top": {}}
    for group, positive in groups.items():
        out["separation"][group] = {
            name: separation(rows, positive, col) for name, col in SCORES.items()
        }
        mules = set(rows.loc[positive, "account_id"])
        gnn = top_mules(rows, SCORES["gnn"], budget) & mules
        beh = top_mules(rows, SCORES["behaviour"], budget) & mules
        out["top"][group] = {
            "mules": len(mules),
            "gnn_top": len(gnn),
            "behaviour_top": len(beh),
            "gnn_only": len(gnn - beh),
            "behaviour_only": len(beh - gnn),
            "both": len(gnn & beh),
        }
    gnn_col, beh_col = SCORES["gnn"], SCORES["behaviour"]
    rho = rows[gnn_col].corr(rows[beh_col], method="spearman")
    rho_mules = rows.loc[is_mule, gnn_col].corr(rows.loc[is_mule, beh_col], method="spearman")
    out["spearman"] = {"all rows": float(rho), "mule rows": float(rho_mules)}
    return out


def diagnostic_report(by_seed: dict[int, dict[str, Any]], dates: list[str]) -> str:
    seeds = sorted(by_seed)
    first = by_seed[seeds[0]]
    lines = [
        "# GNN diagnostic, IBM track (ADR-044): diagnostic, not a result",
        "",
        f"Rows: IBM-track **test** rows (test groups, unseen by the behaviour model) on "
        f"{', '.join(dates)}, **all** mules (no subsampling), seeds {seeds}. Unit: account-date "
        "row. GNN = max PNA score over the account's test-period payments in [D-7d, D) "
        "(as-of graphs); behaviour = LightGBM log-odds. No tuning, no fusion change. "
        "Mean ± sd over seeds (seeds share accounts, so they are not independent).",
        "",
    ]
    metrics = ["roc_auc", "pr_auc", "precision_at_100", "precision_at_500"]
    for group in first["separation"]:
        n = [by_seed[s]["separation"][group]["gnn"]["positives"] for s in seeds]
        rows_n = [by_seed[s]["separation"][group]["gnn"]["rows"] for s in seeds]
        lines += [
            f"## Separation: {group} (mule rows {_mean_sd(n)}, rows {_mean_sd(rows_n)})",
            "",
            "| Score | ROC-AUC | PR-AUC | Precision@100 | Precision@500 |",
            "| --- | --- | --- | --- | --- |",
        ]
        for name in SCORES:
            cells = [
                _mean_sd([by_seed[s]["separation"][group][name][m] for s in seeds]) for m in metrics
            ]
            lines.append(f"| {name} | " + " | ".join(cells) + " |")
        lines.append("")
    lines += [
        "## Complementarity",
        "",
        "Spearman correlation, GNN vs behaviour: all rows "
        + _mean_sd([by_seed[s]["spearman"]["all rows"] for s in seeds])
        + "; mule rows "
        + _mean_sd([by_seed[s]["spearman"]["mule rows"] for s in seeds])
        + ".",
        "",
        "Mule accounts in the top 1% of each score (per score date, either date), summed over"
        " seeds:",
        "",
        "| Group | Mules | GNN top 1% | Behaviour top 1% | GNN only | Behaviour only | Both |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    keys = ["mules", "gnn_top", "behaviour_top", "gnn_only", "behaviour_only", "both"]
    for group in first["top"]:
        sums = [sum(by_seed[s]["top"][group][k] for s in seeds) for k in keys]
        lines.append(f"| {group} | " + " | ".join(f"{v:,}" for v in sums) + " |")
    lines += [
        "",
        "Memorisation groups: a mule 'with GNN training labels' was an end of a laundering "
        "payment in the GNN's training days (09-01..09-06); its scored payments are still all "
        "from the test period. Each group's metrics use that group's mules against all "
        "non-mule rows (the other group's mules left out).",
    ]
    return "\n".join(lines) + "\n"


def diagnostic_main() -> None:
    settings = Settings()
    det = load_detection_params()
    s = det.gnn_fusion
    gnn = pd.read_parquet(Path(settings.output_dir) / s.scores_file)
    dates = sorted(gnn["score_date"].unique())
    seen = laundering_before(settings.local_ibm_csv, GNN_TRAIN_END)
    by_seed: dict[int, dict[str, Any]] = {}
    for seed in det.evaluation.seeds:
        r = prepare_seed(settings, seed, "ibm")
        rows = r.test[r.test["score_date"].isin(dates)].reset_index(drop=True)
        keyed = gnn.set_index(["account_id", "score_date"])[s.column]
        idx = pd.MultiIndex.from_frame(rows[["account_id", "score_date"]])
        rows["gnn_score"] = keyed.reindex(idx).to_numpy()
        coverage = float(rows["gnn_score"].notna().mean())
        rows["gnn_score"] = rows["gnn_score"].fillna(0.0)  # no test-period payment: lowest
        by_seed[seed] = diagnose(rows, seen) | {"coverage": coverage}
        print(f"seed {seed}: {len(rows)} rows, {len(_mules(rows))} mules, coverage {coverage:.3f}")
    names = [pd.Timestamp(d).strftime("%Y-%m-%d") for d in dates]
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gnn_diagnostic.json").write_text(json.dumps(by_seed, indent=1, default=str))
    (folder / "gnn_diagnostic.md").write_text(diagnostic_report(by_seed, names))
    print((folder / "gnn_diagnostic.md").read_text())


# --- Powered evaluation (pre-registered in ADR-044, plan ad8a3fa) --------------------------

ARMS = {  # arm -> score column; "fused_no_gnn" is context only (no claim)
    "behaviour": "behaviour_score",
    "a_fused_gnn": "score_a",
    "b_rank_average": "score_b",
    "fused_no_gnn": "fused_score",
}
CLAIMS = ("a_fused_gnn", "b_rank_average")


def add_arms(rows: pd.DataFrame, gnn: pd.DataFrame, column: str, weight: float) -> pd.DataFrame:
    """Scores of every arm; a missing GNN score is neutral (z = 0, percentile 0.5)."""
    z, _ = gnn_z(rows, gnn, column)
    keyed = gnn.set_index(["account_id", "score_date"])[column]
    raw = pd.Series(
        keyed.reindex(pd.MultiIndex.from_frame(rows[["account_id", "score_date"]])).to_numpy(),
        index=rows.index,
        dtype=float,
    )
    by_date = rows["score_date"]
    gnn_pct = raw.groupby(by_date).rank(pct=True).fillna(0.5)
    beh_pct = rows["behaviour_score"].groupby(by_date).rank(pct=True)
    fused_pct = rows["fused_score"].groupby(by_date).rank(pct=True)
    return rows.assign(
        score_a=logit(rows["fused_score"].to_numpy()) + weight * z,
        score_b=((beh_pct + gnn_pct) / 2).to_numpy(),
        score_c=((fused_pct + gnn_pct) / 2).to_numpy(),  # confirmatory arm (c)
    )


def mule_flags(rows: pd.DataFrame, budget: float, arms: dict[str, str] = ARMS) -> pd.DataFrame:
    """One row per mule account: flagged (any score date) under each arm at `budget`."""
    mules = sorted(_mules(rows))
    out = pd.DataFrame(index=pd.Index(mules, name="account_id"))
    for arm, col in arms.items():
        out[arm] = out.index.isin(list(top_mules(rows, col, budget)))
    return out.reset_index()


def bootstrap_gain(
    units: pd.DataFrame, arm: str, draws: int, seed: int, baseline: str = "behaviour"
) -> tuple[float, float, float]:
    """Pooled recall gain of `arm` over `baseline`, and its 95% percentile CI.

    `units`: one row per (seed, mule). Mule accounts are resampled with replacement,
    clustered by account id (all of a drawn account's units come along).
    """
    diff = units[arm].astype(float) - units[baseline].astype(float)
    per = pd.DataFrame({"n": 1.0, "d": diff}).groupby(units["account_id"]).sum()
    n = per["n"].to_numpy(dtype=float)
    d = per["d"].to_numpy(dtype=float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(len(per), np.full(len(per), 1 / len(per)), size=draws).astype(float)
    gains = np.asarray(counts @ d) / np.asarray(counts @ n)
    lo, hi = np.percentile(gains, [2.5, 97.5])
    return float(d.sum()) / float(n.sum()), float(lo), float(hi)


def powered_report(result: dict[str, Any], p: PoweredSettings, budgets: list[float]) -> str:
    seeds = [str(x) for x in p.test_seeds]
    per = result["per_seed"]
    mules = [per[sd]["mules"] for sd in seeds]
    lines = [
        "# Powered GNN evaluation, IBM track (ADR-044, pre-registered plan ad8a3fa)",
        "",
        f"Held-out test seeds {p.test_seeds_from}-{p.test_seeds_to} ({len(seeds)} seeds; tuning "
        f"seeds 42-43 only chose w = {p.weight:g}). "
        f"Rows: test rows on {', '.join(result['dates'])}, "
        f"mules subsampled to 0.2% of active rows; mules per seed {_mean_sd(mules)} "
        f"({result['units']} (seed, mule) units, {result['accounts']} distinct mule accounts).",
        "",
        "Arms: behaviour (baseline); (a) logit(fused) + w·z(logit GNN max); (b) mean of "
        "behaviour and GNN percentile ranks per date; fused without GNN = context only.",
        "",
        "## Recall, mean ± sd over seeds",
        "",
        "| Budget | " + " | ".join(ARMS) + " |",
        "| --- |" + " --- |" * len(ARMS),
    ]
    for b in budgets:
        cells = [_mean_sd([per[sd][arm][str(b)]["recall"] for sd in seeds]) for arm in ARMS]
        lines.append(f"| {b:.1%} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Precision, mean ± sd over seeds (context: normal accounts overlap across seeds,",
        "so the false-positive side is correlated, not independent evidence)",
        "",
        "| Budget | " + " | ".join(ARMS) + " |",
        "| --- |" + " --- |" * len(ARMS),
    ]
    for b in budgets:
        cells = [_mean_sd([per[sd][arm][str(b)]["precision"] for sd in seeds]) for arm in ARMS]
        lines.append(f"| {b:.1%} | " + " | ".join(cells) + " |")
    lines += [
        "",
        f"## Pre-registered claim: pooled recall gain at {p.claim_budget:.1%} over behaviour",
        "",
        f"Bootstrap: {p.bootstrap_draws:,} draws of mule accounts (clustered by account), "
        f"seed {p.bootstrap_seed}; 95% percentile interval. Two comparisons, judged separately, "
        "no multiplicity correction.",
        "",
        "| Arm | Pooled recall | Gain | 95% CI | Claim |",
        "| --- | --- | --- | --- | --- |",
        f"| behaviour | {result['pooled']['behaviour']:.3f} | - | - | baseline |",
    ]
    for arm in CLAIMS:
        g = result["gain"][arm]
        claim = "gain" if g["lo"] > 0 else ("loss" if g["hi"] < 0 else "no claim (CI includes 0)")
        lines.append(
            f"| {arm} | {result['pooled'][arm]:.3f} | {g['gain']:+.3f} | "
            f"[{g['lo']:+.3f}, {g['hi']:+.3f}] | {claim} |"
        )
    ctx = result["pooled"]["fused_no_gnn"]
    lines += ["", f"Context (no claim): fused without GNN, pooled recall {ctx:.3f}."]
    return "\n".join(lines) + "\n"


def run_seeds(
    seeds: list[int], arms: dict[str, str], claim_budget: float, weight: float
) -> tuple[list[Any], dict[str, Any], pd.DataFrame]:
    """Per-seed metrics of every arm and per-(seed, mule) flags at the claim budget."""
    settings = Settings()
    det = load_detection_params()
    s = det.gnn_fusion
    gnn = pd.read_parquet(Path(settings.output_dir) / s.scores_file)
    dates = sorted(gnn["score_date"].unique())
    per_seed: dict[str, Any] = {}
    units = []
    for seed in seeds:
        r = prepare_seed(settings, seed, "ibm")
        rows = r.evaluated[r.evaluated["score_date"].isin(dates)].reset_index(drop=True)
        rows = add_arms(rows, gnn, s.column, weight)
        per_seed[str(seed)] = {"mules": float(len(_mules(rows)))} | {
            arm: {
                str(b): {
                    k: v
                    for k, v in evaluate(rows, col, b, r.first_credit).items()
                    if k in (*METRICS, "flagged_accounts")
                }  # fmt: skip
                for b in det.evaluation.budgets
            }
            for arm, col in arms.items()
        }
        units.append(mule_flags(rows, claim_budget, arms).assign(seed=seed))
        print(f"seed {seed}: {len(rows)} rows, {len(_mules(rows))} mules", flush=True)
    return dates, per_seed, pd.concat(units, ignore_index=True)


def powered_main() -> None:
    settings = Settings()
    det = load_detection_params()
    p = det.gnn_fusion.powered
    budgets = det.evaluation.budgets
    dates, per_seed, all_units = run_seeds(p.test_seeds, ARMS, p.claim_budget, p.weight)
    result = {
        "dates": [pd.Timestamp(d).strftime("%Y-%m-%d") for d in dates],
        "units": len(all_units),
        "accounts": int(all_units["account_id"].nunique()),
        "pooled": {arm: float(all_units[arm].mean()) for arm in ARMS},
        "gain": {
            arm: dict(
                zip(
                    ("gain", "lo", "hi"),
                    bootstrap_gain(all_units, arm, p.bootstrap_draws, p.bootstrap_seed),
                    strict=True,
                )
            )  # fmt: skip
            for arm in CLAIMS
        },
        "per_seed": per_seed,
    }
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gnn_powered.json").write_text(json.dumps(result, indent=1, default=str))
    all_units.to_csv(folder / "gnn_powered_units.csv", index=False)
    (folder / "gnn_powered.md").write_text(powered_report(result, p, budgets))
    print((folder / "gnn_powered.md").read_text())


# --- Confirmatory test (pre-registered in ADR-044, plan c618d20) ---------------------------

CONFIRM_ARMS = {  # baseline first; behaviour is context only (no claim)
    "fused_no_gnn": "fused_score",
    "c_fused_rank_gnn": "score_c",
    "behaviour": "behaviour_score",
}
CONFIRM_BASELINE, CONFIRM_CLAIM = "fused_no_gnn", "c_fused_rank_gnn"


def confirm_report(result: dict[str, Any], p: ConfirmSettings, budgets: list[float]) -> str:
    seeds = [str(x) for x in p.test_seeds]
    per = result["per_seed"]
    mules = [per[sd]["mules"] for sd in seeds]
    head = "| Budget | " + " | ".join(CONFIRM_ARMS) + " |"
    lines = [
        "# Confirmatory GNN test, IBM track (ADR-044, pre-registered plan c618d20)",
        "",
        f"Fresh seeds {p.test_seeds_from}-{p.test_seeds_to} ({len(seeds)} seeds; 42-66 not "
        f"used). Rows: test rows on {', '.join(result['dates'])}, mules subsampled to 0.2% of "
        f"active rows; mules per seed {_mean_sd(mules)} ({result['units']} (seed, mule) units, "
        f"{result['accounts']} distinct mule accounts; {result['seen_accounts']} of them also "
        "mules in seeds 44-66).",
        "",
        "Baseline: fused without GNN. (c): mean of fused and GNN max percentile ranks per "
        "date (equal weights, no tuning). Behaviour = context only.",
        "",
        "## Recall, mean ± sd over seeds",
        "",
        head,
        "| --- |" + " --- |" * len(CONFIRM_ARMS),
    ]
    for b in budgets:
        cells = [_mean_sd([per[sd][a][str(b)]["recall"] for sd in seeds]) for a in CONFIRM_ARMS]
        lines.append(f"| {b:.1%} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Precision, mean ± sd over seeds (context: normal accounts overlap across seeds,",
        "so the false-positive side is correlated, not independent evidence)",
        "",
        head,
        "| --- |" + " --- |" * len(CONFIRM_ARMS),
    ]
    for b in budgets:
        cells = [_mean_sd([per[sd][a][str(b)]["precision"] for sd in seeds]) for a in CONFIRM_ARMS]
        lines.append(f"| {b:.1%} | " + " | ".join(cells) + " |")
    g = result["gain"]
    claim = "gain" if g["lo"] > 0 else ("loss" if g["hi"] < 0 else "no claim (CI includes 0)")
    pooled = result["pooled"]
    lines += [
        "",
        f"## Pre-registered claim: pooled recall gain at {p.claim_budget:.1%}, (c) - fused "
        "without GNN",
        "",
        f"Bootstrap: {p.bootstrap_draws:,} draws of mule accounts (clustered by account), "
        f"seed {p.bootstrap_seed}; 95% percentile interval. One comparison.",
        "",
        "| Arm | Pooled recall | Gain | 95% CI | Claim |",
        "| --- | --- | --- | --- | --- |",
        f"| {CONFIRM_BASELINE} | {pooled[CONFIRM_BASELINE]:.3f} | - | - | baseline |",
        f"| {CONFIRM_CLAIM} | {pooled[CONFIRM_CLAIM]:.3f} | {g['gain']:+.3f} | "
        f"[{g['lo']:+.3f}, {g['hi']:+.3f}] | {claim} |",
        "",
        f"Context (no claim): behaviour alone, pooled recall {pooled['behaviour']:.3f}.",
    ]
    return "\n".join(lines) + "\n"


def confirm_main() -> None:
    settings = Settings()
    det = load_detection_params()
    p = det.gnn_fusion.confirm
    folder = Path(settings.output_dir) / "detection"
    seen_csv = folder / "gnn_powered_units.csv"
    seen = set(pd.read_csv(seen_csv)["account_id"]) if seen_csv.exists() else set()
    dates, per_seed, all_units = run_seeds(p.test_seeds, CONFIRM_ARMS, p.claim_budget, 0.0)
    gain = bootstrap_gain(
        all_units, CONFIRM_CLAIM, p.bootstrap_draws, p.bootstrap_seed, CONFIRM_BASELINE
    )
    accounts = set(all_units["account_id"])
    result = {
        "dates": [pd.Timestamp(d).strftime("%Y-%m-%d") for d in dates],
        "units": len(all_units),
        "accounts": len(accounts),
        "seen_accounts": len(accounts & seen) if seen else "n/a",
        "pooled": {arm: float(all_units[arm].mean()) for arm in CONFIRM_ARMS},
        "gain": dict(zip(("gain", "lo", "hi"), gain, strict=True)),
        "per_seed": per_seed,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gnn_confirm.json").write_text(json.dumps(result, indent=1, default=str))
    all_units.to_csv(folder / "gnn_confirm_units.csv", index=False)
    (folder / "gnn_confirm.md").write_text(confirm_report(result, p, det.evaluation.budgets))
    print((folder / "gnn_confirm.md").read_text())


if __name__ == "__main__":
    if "--confirm" in sys.argv:
        confirm_main()
    elif "--powered" in sys.argv:
        powered_main()
    elif "--diagnostic" in sys.argv:
        diagnostic_main()
    else:
        main()
