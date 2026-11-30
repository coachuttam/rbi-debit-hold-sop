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

from mule_sop.config import Settings
from mule_sop.detection import behaviour
from mule_sop.detection.dataset import assign_split, build_panel, feature_columns, score_dates
from mule_sop.detection.evaluate import evaluate, rules_score
from mule_sop.detection.fusion import fit_fusion, fuse, fused_reasons, pushes, risk_score
from mule_sop.detection.params import DetectionParams, load_detection_params
from mule_sop.simulator.ibm import load_ibm_sample
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import data_span_days, simulate

METHODS = {"rules": "rules_score", "behaviour": "behaviour_score", "fused": "fused_score"}


def score_panel(panel: pd.DataFrame, det: DetectionParams) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit on train rows, score test rows with all three methods."""
    cols = feature_columns(panel)
    train = panel[panel["split"] == "train"].reset_index(drop=True)
    test = panel[panel["split"] == "test"].reset_index(drop=True)
    y = train["is_mule"].to_numpy()
    oof = behaviour.out_of_fold(train[cols], y, train["group"], det.behaviour, det.seed)
    model = behaviour.train(train[cols], y, det.behaviour, det.seed)
    fusion_train = pd.DataFrame({"behaviour": oof, "profile": train["profile_score"]})
    fusion = fit_fusion(fusion_train, y, det.fusion, det.seed)
    test["behaviour_score"] = behaviour.logit(model, test[cols])
    inputs = pd.DataFrame({"behaviour": test["behaviour_score"], "profile": test["profile_score"]})
    test["fused_score"] = fuse(fusion, inputs, det.fusion)
    test["rules_score"] = rules_score(test, det.rules)
    extras = {"model": model, "fusion": fusion, "cols": cols, "inputs": inputs}
    return test, extras


def examples(
    test: pd.DataFrame, extras: dict[str, Any], det: DetectionParams, n: int = 3
) -> list[dict[str, Any]]:
    """Fused score and top reasons for the highest-scored test mules and look-alikes."""
    out = []
    for label in ("mule", "genuine_lookalike"):
        rows = test[test["label"] == label].sort_values("fused_score", ascending=False)
        rows = rows.drop_duplicates("account_id").head(n)
        shap = behaviour.contributions(extras["model"], rows[extras["cols"]])
        push = pushes(extras["fusion"], extras["inputs"].loc[rows.index], det.fusion)
        for i in rows.index:
            row: dict[str, Any] = rows.loc[i].to_dict()
            b = behaviour.top_reasons(shap.loc[i], rows.loc[i], det.behaviour.top_reasons)
            reasons = fused_reasons(push.loc[i], b, row["profile_reason"], det.fusion.top_reasons)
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


def report(
    results: dict[str, Any],
    det: DetectionParams,
    counts: dict[str, Any],
    shown: list[dict[str, Any]],
) -> str:
    """Markdown report: default-budget table, recall across budgets, examples."""
    default = det.evaluation.default_budget
    lines = ["# Detection evaluation (laptop sample, synthetic data)", ""]
    lines += [f"- {k}: {v}" for k, v in counts.items()] + [""]
    keys = sorted({k for r in results.values() for k in r[default]})
    lines += [f"## All metrics at {default:.1%} of active accounts per day", ""]
    lines += ["| metric | " + " | ".join(METHODS) + " |", "|---" * (len(METHODS) + 1) + "|"]
    for k in keys:
        cells = [f"{results[m][default].get(k, np.nan):.3g}" for m in METHODS]
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    lines += ["", "## Recall and false-positive rates by budget", ""]
    head = [f"{m} @{b:.1%}" for m in METHODS for b in det.evaluation.budgets]
    lines += ["| metric | " + " | ".join(head) + " |", "|---" * (len(head) + 1) + "|"]
    for k in ("recall", "recall_fast", "recall_slow_drain", "recall_ibm",
              "fp_rate_lookalike", "fp_rate_normal"):  # fmt: skip
        cells = [
            f"{results[m][b].get(k, np.nan):.3g}" for m in METHODS for b in det.evaluation.budgets
        ]
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    lines += ["", "## Example fused scores and reasons", ""]
    for e in shown:
        lines.append(
            f"- **{e['label']}** ({e['variant'] or e['occupation']}), score {e['score']:.2f}:"
        )
        lines += [f"  - {r}" for r in e["reasons"]] or ["  - (no raising reason)"]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the whole evaluation on the local sample and write the report."""
    t0 = time.time()
    settings = Settings()
    sim_params = load_params(settings.simulator_file)
    det = load_detection_params()
    base = load_ibm_sample(settings, sim_params.base.sample, sim_params.seed)
    sim = simulate(base, sim_params)
    start = pd.Timestamp(base["ts"].min()).normalize()
    dates = score_dates(start, data_span_days(base, start))
    panel = build_panel(sim.transactions, sim.accounts, sim.labels, dates, det)
    panel = assign_split(panel, dates, det.split, det.seed)
    test, extras = score_panel(panel, det)
    first_credit = sim.transactions.groupby("to_acct")["ts"].min()
    results = {
        m: {b: evaluate(test, col, b, first_credit) for b in det.evaluation.budgets}
        for m, col in METHODS.items()
    }
    train = panel[panel["split"] == "train"]
    mules_train = train.loc[train["is_mule"] == 1, "account_id"].nunique()
    coef = extras["fusion"].named_steps["lr"].coef_[0]
    counts = {
        "score dates": f"{dates[0].date()} to {dates[-1].date()}",
        "train score dates": det.split.train_days,
        "panel rows": len(panel),
        "train rows / mule accounts": f"{len(train)} / {mules_train}",
        "test rows / accounts": f"{len(test)} / {test['account_id'].nunique()}",
        "active accounts per test day (median)": int(test.groupby("score_date").size().median()),
        "features": len(extras["cols"]),
        "fusion coefficients (standardised)": dict(
            zip(det.fusion.enabled(), np.round(coef, 2).tolist(), strict=True)
        ),
        "runtime seconds": round(time.time() - t0),
    }
    folder = Path(settings.output_dir) / "detection"
    folder.mkdir(parents=True, exist_ok=True)
    shown = examples(test, extras, det)
    (folder / "report.md").write_text(report(results, det, counts, shown))
    (folder / "metrics.json").write_text(
        json.dumps({m: {str(b): r for b, r in v.items()} for m, v in results.items()}, indent=1)
    )
    print((folder / "report.md").read_text())


if __name__ == "__main__":
    main()
