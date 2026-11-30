"""Evaluation against a rules-only baseline (ADR-024).

Each test score date flags the top `budget` share of that day's active accounts
(at least one). Account-level results over the test period:

- recall@budget: share of test mule accounts flagged at least once, overall and per
  variant (`fast`, held-out `slow_drain`, `ibm`);
- median days from open to first flag (and from first credit to first flag), mules;
- false-positive rate: share flagged at least once, for genuine look-alikes (also by
  occupation and by new/old account) and for normal accounts, separately.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from mule_sop.schemas import Label


class RuleSettings(BaseModel):
    min_new_senders_7d: float
    min_pass_through_3d: float
    min_credit_3d: float
    min_profile_excess: float


class EvaluationSettings(BaseModel):
    budgets: list[float] = Field(min_length=1)
    default_budget: float = Field(gt=0, lt=1)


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
    flagged = flag(panel, score, budget).groupby("account_id")["score_date"].min()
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
    return out
