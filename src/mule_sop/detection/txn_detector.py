"""aml-pipeline's LightGBM transaction detector as an account-level component (ADR-030).

`train_detector` (aml-pipeline `src/model.py`, via `_compat`) is retrained here on IBM
rows of the HI-Small sample: training dates only, and no transaction that touches a
test-group account or a fusion-fold account. Its leaky format/currency/cross-bank
features are dropped (ADR-019). Every transaction is then scored, and each account
gets the max and mean score of its transactions in the trailing window before the
score date. Fusion fits only on fusion-fold accounts, whose transactions the detector
never trained on.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field


class DetectorSettings(BaseModel):
    window_days: float = Field(gt=0)
    validation_share: float = Field(gt=0, lt=1)
    fusion_share: float = Field(gt=0, lt=1)


def training_rows(per_txn: pd.DataFrame, cutoff: pd.Timestamp, excluded: set[str]) -> pd.Series:
    """IBM rows before `cutoff` that touch no excluded account."""
    ibm = ~per_txn["synthetic"].astype(bool)
    early = per_txn["ts"] < cutoff
    clean = ~(per_txn["from_acct"].isin(excluded) | per_txn["to_acct"].isin(excluded))
    return ibm & early & clean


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
    scored: pd.DataFrame, ids: pd.Index, score_date: pd.Timestamp, window_days: float
) -> pd.DataFrame:
    """Max and mean transaction score per account over the trailing window (0 if none)."""
    since = score_date - pd.Timedelta(days=window_days)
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
