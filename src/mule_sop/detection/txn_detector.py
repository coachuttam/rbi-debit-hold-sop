"""aml-pipeline's LightGBM transaction detector as an account-level component (ADR-030, ADR-033).

`train_detector` (aml-pipeline `src/model.py`, via `_compat`) is retrained on the
track's own transactions before a time cutoff (time-only split; no account
exclusion). Leaky format/currency/cross-bank features are dropped (ADR-019). Account
scores (max and mean over the trailing window) use **only transactions after the
cutoff**, so no account score comes from a transaction the detector trained on; an
account can still appear on both sides of the cutoff (reported as overlap).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field


class DetectorSettings(BaseModel):
    window_days: float = Field(gt=0)
    validation_share: float = Field(gt=0, lt=1)
    fit_days: float = Field(gt=0)  # train on transactions before start + fit_days


def training_rows(per_txn: pd.DataFrame, cutoff: pd.Timestamp) -> pd.Series:
    """Every transaction of the track before `cutoff` (time-only split)."""
    rows: pd.Series = per_txn["ts"] < cutoff
    return rows


def fit_detector(
    per_txn: pd.DataFrame, rows: pd.Series, columns: list[str], s: DetectorSettings
) -> Any:
    """aml-pipeline `train_detector` on `rows` (time-ordered); last share = validation."""
    from mule_sop._compat.pipeline import DaySplit, train_detector

    data = per_txn[rows.to_numpy()].sort_values("ts", kind="stable")
    n = len(data)
    split = DaySplit(train_end=int(n * (1 - s.validation_share)), validation_end=n, total=n)
    features = data[columns].to_numpy(dtype=np.float32)
    truth = data["is_laundering"].to_numpy().astype(int)
    return train_detector(features, truth, split, columns)


def score_transactions(detector: Any, per_txn: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """ts, from_acct, to_acct and the detector's laundering probability per transaction."""
    probability = detector.model.predict_proba(per_txn[columns].to_numpy(dtype=np.float32))[:, 1]
    return per_txn[["ts", "from_acct", "to_acct"]].assign(score=np.asarray(probability))


def account_scores_at(
    scored: pd.DataFrame,
    ids: pd.Index,
    score_date: pd.Timestamp,
    window_days: float,
    not_before: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Max and mean transaction score per account over the trailing window (0 if none).

    Transactions before `not_before` (the detector's training period) are ignored.
    """
    since = score_date - pd.Timedelta(days=window_days)
    if not_before is not None:
        since = max(since, not_before)
    recent = scored[(scored["ts"] >= since) & (scored["ts"] < score_date)]
    sides = pd.concat(
        [
            recent[["from_acct", "score"]].rename(columns={"from_acct": "account_id"}),
            recent[["to_acct", "score"]].rename(columns={"to_acct": "account_id"}),
        ]
    )
    g = sides.groupby("account_id")["score"]
    out = pd.DataFrame({"transaction_max": g.max(), "transaction_mean": g.mean()})
    return out.reindex(ids).fillna(0.0).rename_axis("account_id")
