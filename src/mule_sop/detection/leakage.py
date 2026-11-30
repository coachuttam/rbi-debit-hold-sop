"""Leakage probe: can model inputs tell simulated accounts from IBM ones? (ADR-028).

On genuine accounts only (normal and look-alike, so mule signal cannot help), a
LightGBM classifier predicts "simulated" (no "bank/" prefix in the id) from the model's
inputs. Out-of-fold AUC with GroupKFold by account: 0.5 = no provenance cue; near 1 =
the inputs reveal which rows the simulator made, and mule results may ride on that.
"""

from __future__ import annotations

from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from mule_sop.schemas import Label


def is_simulated(account_ids: pd.Series) -> np.ndarray:
    """Simulated accounts have no "bank/" prefix (IBM ids are "bank/account")."""
    return np.asarray(~account_ids.astype(str).str.contains("/", regex=False), dtype=int)


def _oof_auc(
    x: pd.DataFrame, y: np.ndarray, groups: pd.Series, seed: int, folds: int = 5
) -> dict[str, Any]:
    """Out-of-fold AUC (GroupKFold) of a small LightGBM, plus its top features by gain."""
    columns = list(x.columns)
    scores = np.zeros(len(y))
    gain = pd.Series(0.0, index=columns)
    for fit, held in GroupKFold(n_splits=folds).split(x, y, groups):
        model = lgb.LGBMClassifier(
            n_estimators=200, learning_rate=0.05, num_leaves=15, random_state=seed,
            deterministic=True, force_row_wise=True, verbose=-1,
        )  # fmt: skip
        model.fit(x.iloc[fit], y[fit])
        scores[held] = np.asarray(model.predict_proba(x.iloc[held]))[:, 1]
        gain += pd.Series(model.booster_.feature_importance("gain"), index=columns)
    top = (gain / gain.sum()).sort_values(ascending=False).head(5)
    return {
        "auc": float(roc_auc_score(y, scores)),
        "top_features": [(str(k), round(float(v), 3)) for k, v in top.items()],
    }


def provenance_probe(
    panel: pd.DataFrame, columns: list[str], seed: int, max_rows: int = 60_000
) -> dict[str, Any]:
    """Out-of-fold AUC of predicting simulated provenance (genuine accounts only)."""
    genuine = panel[panel["label"] != Label.MULE.value]
    if len(genuine) > max_rows:
        genuine = genuine.sample(max_rows, random_state=seed)
    y = is_simulated(genuine["account_id"])
    if y.min() == y.max():
        return {"auc": float("nan"), "simulated_share": float(y.mean()), "top_features": []}
    out = _oof_auc(genuine[columns].astype(float), y, genuine["account_id"], seed)
    return {**out, "simulated_share": float(y.mean())}


CONSTRUCTION = ["account_age_days", "days_to_first_credit", "days_to_first_big_credit"]


def construction_probe(panel: pd.DataFrame, seed: int, max_rows: int = 60_000) -> dict[str, Any]:
    """AUC of predicting mule from the simulator's planted timing alone (ADR-033).

    Account age and days to first (big) credit come from simulated open dates and the
    quiet-period assumption, not from observed behaviour. A high AUC means results can
    lean on what the simulator planted.
    """
    rows = panel if len(panel) <= max_rows else panel.sample(max_rows, random_state=seed)
    y = rows["is_mule"].to_numpy().astype(int)
    if y.min() == y.max():
        return {"auc": float("nan"), "top_features": []}
    return _oof_auc(rows[CONSTRUCTION].astype(float), y, rows["group"], seed)
