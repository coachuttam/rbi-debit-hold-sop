"""Evaluation against a rules-only baseline (ADR-024).

Each test score date flags the top `budget` share of that day's active accounts
(at least one). Account-level results over the test period:

- recall@budget: share of test mule accounts flagged at least once, overall and per
  variant (`fast`, held-out `slow_drain`, `ibm`);
- median days from open to first flag (and from first credit to first flag), mules;
- false-positive rate: share flagged at least once, for genuine look-alikes (also by
  occupation and by new/old account) and for normal accounts, separately;
- precision (flagged mule accounts / flagged accounts), flags per day, and absolute
  flagged/total account counts per group, plus how many mules are active per day
  against the number of flags (ADR-026).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from mule_sop.schemas import Label

GROUPS = [
    "synthetic_fast",
    "synthetic_slow_drain",
    "ibm_mule",
    "lookalike",
    "normal_synthetic",
    "normal_ibm",
]


def account_group(accounts: pd.DataFrame) -> pd.Series:
    """Reporting group per account; simulated accounts have no "bank/" prefix."""
    synthetic = ~accounts.index.to_series().str.contains("/", regex=False)
    label, variant = accounts["label"], accounts["variant"].fillna("")
    group = np.select(
        [
            (label == Label.MULE.value) & (variant == "ibm"),
            label == Label.MULE.value,
            label == Label.GENUINE_LOOKALIKE.value,
            synthetic,
        ],
        ["ibm_mule", "synthetic_" + variant, "lookalike", "normal_synthetic"],
        default="normal_ibm",
    )
    return pd.Series(group, index=accounts.index)


class RuleSettings(BaseModel):
    min_new_senders_7d: float
    min_pass_through_3d: float
    min_credit_3d: float
    min_profile_excess: float


class EvaluationSettings(BaseModel):
    budgets: list[float] = Field(min_length=1)
    default_budget: float = Field(gt=0, lt=1)
    test_mule_share: float = Field(gt=0, lt=1)
    seeds: list[int] = Field(min_length=1)


def rules_score(panel: pd.DataFrame, s: RuleSettings) -> np.ndarray:
    """Number of rule hits, plus a sub-1 tie-break on credits in the last 3 days."""
    hits = (
        (panel["receiver_new_senders_7d"] >= s.min_new_senders_7d).astype(int)
        + (
            (panel["pass_through_ratio_3d_asof"] >= s.min_pass_through_3d)
            & (panel["credit_sum_3d_asof"] >= s.min_credit_3d)
        ).astype(int)
        + (panel["is_hub"] > 0).astype(int)
        + (panel["profile_excess"] >= s.min_profile_excess).astype(int)
    )
    tie = panel["credit_sum_3d_asof"].rank(pct=True) * 0.999
    return np.asarray(hits + tie, dtype=float)


def flag(panel: pd.DataFrame, score: str, budget: float) -> pd.DataFrame:
    """Rows flagged: the top `budget` share of each score date (at least one)."""
    rank = panel.groupby("score_date")[score].rank(ascending=False, method="first")
    size = panel.groupby("score_date")["account_id"].transform("size")
    keep = (rank <= np.maximum(1, np.ceil(budget * size))).to_numpy()
    flagged: pd.DataFrame = panel[keep]
    return flagged


def _accounts(panel: pd.DataFrame) -> pd.DataFrame:
    cols = ["account_id", "label", "role", "variant", "occupation", "open_date"]
    return panel.drop_duplicates("account_id")[cols].set_index("account_id")


def evaluate(
    panel: pd.DataFrame, score: str, budget: float, first_credit: pd.Series
) -> dict[str, float]:
    """Account-level metrics on the test panel for one score column and budget."""
    accounts = _accounts(panel)
    flags = flag(panel, score, budget)
    flagged = flags.groupby("account_id")["score_date"].min()
    accounts["flag_date"] = flagged.reindex(accounts.index)
    accounts["flagged"] = accounts["flag_date"].notna()
    out: dict[str, float] = {}
    mules = accounts[accounts["label"] == Label.MULE.value]
    out["recall"] = float(mules["flagged"].mean()) if len(mules) else np.nan
    out["mules"] = float(len(mules))
    for variant, group in mules.groupby("variant"):
        out[f"recall_{variant}"] = float(group["flagged"].mean())
        out[f"mules_{variant}"] = float(len(group))
    hit = mules[mules["flagged"]]
    opened = (hit["flag_date"] - hit["open_date"]).dt.total_seconds() / 86_400
    credited = (hit["flag_date"] - first_credit.reindex(hit.index)).dt.total_seconds() / 86_400
    out["median_days_open_to_flag"] = float(opened.median()) if len(hit) else np.nan
    out["median_days_first_credit_to_flag"] = float(credited.median()) if len(hit) else np.nan
    look = accounts[accounts["label"] == Label.GENUINE_LOOKALIKE.value]
    normal = accounts[accounts["label"] == Label.NORMAL.value]
    out["fp_rate_lookalike"] = float(look["flagged"].mean()) if len(look) else np.nan
    out["fp_rate_normal"] = float(normal["flagged"].mean()) if len(normal) else np.nan
    for occupation, group in look.groupby("occupation"):
        out[f"fp_lookalike_{occupation}"] = float(group["flagged"].mean())
        out[f"lookalikes_{occupation}"] = float(len(group))
    days_open = (panel["score_date"] - panel["open_date"]).dt.days
    age = days_open.groupby(panel["account_id"]).min().reindex(look.index)
    for name, part in (("new", look[age <= 30]), ("old", look[age > 30])):
        out[f"fp_lookalike_{name}"] = float(part["flagged"].mean()) if len(part) else np.nan
    for variant, rows in mules.groupby("variant"):
        hit_v = rows[rows["flagged"]]
        days = (hit_v["flag_date"] - first_credit.reindex(hit_v.index)).dt.total_seconds() / 86_400
        out[f"median_days_first_credit_to_flag_{variant}"] = (
            float(days.median()) if len(hit_v) else np.nan
        )
    kinds = account_group(accounts)
    for kind in GROUPS:
        in_group = accounts[kinds == kind]
        out[f"flagged_{kind}"] = float(in_group["flagged"].sum())
        out[f"accounts_{kind}"] = float(len(in_group))
    n_flagged = int(accounts["flagged"].sum())
    out["flagged_accounts"] = float(n_flagged)
    out["precision"] = float(mules["flagged"].sum() / n_flagged) if n_flagged else np.nan
    days_tested = panel["score_date"].nunique()
    out["flags_per_day"] = float(len(flags) / days_tested)
    out["active_per_day"] = float(len(panel) / days_tested)
    mule_rows = panel["label"] == Label.MULE.value
    out["active_mules_per_day"] = float(mule_rows.sum() / days_tested)
    out["mule_share_of_active"] = float(mule_rows.mean())
    return out


def subsample_mules(test: pd.DataFrame, share: float, seed: int) -> pd.DataFrame:
    """Keep a seeded subset of test mule accounts so mules are ~`share` of active rows.

    The same fraction of accounts is kept in every variant (at least one each), and a
    kept account keeps all its rows; genuine rows are untouched (ADR-033).
    """
    is_mule = test["label"] == Label.MULE.value
    mule_rows, other_rows = int(is_mule.sum()), int((~is_mule).sum())
    if mule_rows == 0:
        return test
    target = share / (1 - share) * other_rows
    fraction = min(1.0, target / mule_rows)
    rng = np.random.default_rng(seed)
    keep: list[str] = []
    accounts = test.loc[is_mule, ["account_id", "variant"]].drop_duplicates("account_id")
    for _, group in accounts.groupby("variant"):
        ids = sorted(group["account_id"])
        n = max(1, round(fraction * len(ids)))
        keep += [ids[i] for i in rng.permutation(len(ids))[:n]]
    kept: pd.DataFrame = test[~is_mule | test["account_id"].isin(keep)]
    return kept
