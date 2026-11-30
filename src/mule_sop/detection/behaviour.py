"""Behaviour model: LightGBM on account features, with SHAP reasons (ADR-022).

LightGBM's own TreeSHAP (`pred_contrib=True`) gives exact per-feature pushes in
log-odds. Out-of-fold scores (GroupKFold by ring/account) are what fusion trains on,
so fusion never sees a score the behaviour model fitted on the same group.
"""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.model_selection import GroupKFold

from mule_sop.detection.reasons import plain_reason


class BehaviourSettings(BaseModel):
    n_estimators: int = Field(gt=0)
    learning_rate: float = Field(gt=0)
    num_leaves: int = Field(gt=1)
    min_child_samples: int = Field(gt=0)
    subsample: float = Field(gt=0, le=1)
    colsample_bytree: float = Field(gt=0, le=1)
    folds: int = Field(ge=2)
    top_reasons: int = Field(gt=0)


def train(x: pd.DataFrame, y: np.ndarray, s: BehaviourSettings, seed: int) -> lgb.LGBMClassifier:
    """Fit LightGBM; positives weighted up to balance the classes."""
    positives = max(int(y.sum()), 1)
    model = lgb.LGBMClassifier(
        n_estimators=s.n_estimators,
        learning_rate=s.learning_rate,
        num_leaves=s.num_leaves,
        min_child_samples=s.min_child_samples,
        subsample=s.subsample,
        subsample_freq=1,
        colsample_bytree=s.colsample_bytree,
        scale_pos_weight=(len(y) - positives) / positives,
        random_state=seed,
        deterministic=True,
        force_row_wise=True,
        verbose=-1,
    )
    return model.fit(x, y)


def logit(model: lgb.LGBMClassifier, x: pd.DataFrame) -> np.ndarray:
    """Raw score (log-odds); ranks like the probability and adds like SHAP."""
    return np.asarray(model.predict(x, raw_score=True), dtype=float)


def out_of_fold(
    x: pd.DataFrame, y: np.ndarray, groups: pd.Series, s: BehaviourSettings, seed: int
) -> np.ndarray:
    """Each training row scored by a model that never saw its group."""
    scores = np.zeros(len(y))
    for fit_rows, held_rows in GroupKFold(n_splits=s.folds).split(x, y, groups):
        if y[fit_rows].sum() == 0:
            continue  # no positives to learn from; leave 0 for this fold
        model = train(x.iloc[fit_rows], y[fit_rows], s, seed)
        scores[held_rows] = logit(model, x.iloc[held_rows])
    return scores


def contributions(model: lgb.LGBMClassifier, x: pd.DataFrame) -> pd.DataFrame:
    """Exact TreeSHAP push of each feature per row (bias column dropped)."""
    values = np.asarray(model.predict(x, pred_contrib=True))
    return pd.DataFrame(values[:, :-1], columns=x.columns, index=x.index)


def top_reasons(shap_row: pd.Series, value_row: pd.Series, top: int) -> list[tuple[float, str]]:
    """The `top` features that raise the score most, as (push, sentence)."""
    pushes = shap_row.astype(float)
    raising = pushes[pushes > 0].sort_values(ascending=False).head(top)
    out = []
    for feature, push in raising.items():
        value = float(value_row.loc[str(feature)])
        out.append((float(push), plain_reason(str(feature), value, float(push))))
    return out
