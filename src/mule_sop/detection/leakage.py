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


def provenance_probe(
    panel: pd.DataFrame, columns: list[str], seed: int, max_rows: int = 60_000, folds: int = 5
) -> dict[str, Any]:
    """Out-of-fold AUC of predicting simulated provenance, and the probe's top features."""
    genuine = panel[panel["label"] != Label.MULE.value]
    if len(genuine) > max_rows:
        genuine = genuine.sample(max_rows, random_state=seed)
    x, y = genuine[columns].astype(float), is_simulated(genuine["account_id"])
    if y.min() == y.max():
        return {"auc": float("nan"), "simulated_share": float(y.mean()), "top_features": []}
    scores = np.zeros(len(y))
    gain = pd.Series(0.0, index=columns)
    for fit, held in GroupKFold(n_splits=folds).split(x, y, genuine["account_id"]):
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
        "simulated_share": float(y.mean()),
        "top_features": [(str(k), round(float(v), 3)) for k, v in top.items()],
    }
