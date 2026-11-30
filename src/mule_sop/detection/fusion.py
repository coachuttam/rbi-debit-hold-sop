"""Fusion: logistic regression over component scores -> one score + top reasons (ADR-023).

Trained only on out-of-fold / validation-period component scores, so it never sees a
behaviour score fitted on the same ring or account. Each component's push is
coefficient x standardised value; the reasons are the components' own sentences,
ranked by push (a behaviour push is shared across its SHAP reasons).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from mule_sop.schemas import RiskScore

ALL_COMPONENTS = (
    "onboarding",
    "behaviour",
    "profile",
    "transaction_max",
    "transaction_mean",
    "gnn",
    "external",
)


class FusionSettings(BaseModel):
    components: dict[str, bool]
    C: float = Field(gt=0)
    top_reasons: int = Field(gt=0)

    def enabled(self) -> list[str]:
        """Switched-on components, in a fixed order."""
        return [c for c in ALL_COMPONENTS if self.components.get(c, False)]


def _inputs(scores: pd.DataFrame, s: FusionSettings) -> pd.DataFrame:
    cols = s.enabled()
    missing = [c for c in cols if c not in scores or scores[c].isna().any()]
    if missing:
        raise ValueError(f"enabled fusion components without a score on every row: {missing}")
    return scores[cols].astype(float)


def fit_fusion(scores: pd.DataFrame, y: np.ndarray, s: FusionSettings, seed: int) -> Pipeline:
    """Standardise the enabled component scores and fit a balanced logistic regression."""
    model = Pipeline(
        [
            ("scale", StandardScaler()),
            ("lr", LogisticRegression(C=s.C, class_weight="balanced", random_state=seed)),
        ]
    )
    return model.fit(_inputs(scores, s), y)


def fuse(model: Pipeline, scores: pd.DataFrame, s: FusionSettings) -> np.ndarray:
    """Fused mule probability per row."""
    return np.asarray(model.predict_proba(_inputs(scores, s))[:, 1])


def pushes(model: Pipeline, scores: pd.DataFrame, s: FusionSettings) -> pd.DataFrame:
    """Each component's push on the fused log-odds: coefficient x standardised value."""
    x = model.named_steps["scale"].transform(_inputs(scores, s))
    coef = model.named_steps["lr"].coef_[0]
    return pd.DataFrame(x * coef, columns=s.enabled(), index=scores.index)


def fused_reasons(
    push: pd.Series,
    behaviour_reasons: list[tuple[float, str]],
    profile_reason: str | None,
    top: int,
    others: dict[str, str] | None = None,
) -> list[str]:
    """Top reasons across components, largest push first; only components that raise.

    `others` maps further components (e.g. transaction_max) to their own sentence.
    """
    candidates: list[tuple[float, str]] = []
    b = float(push.get("behaviour", 0.0))
    total = sum(p for p, _ in behaviour_reasons)
    if b > 0 and total > 0:
        candidates += [(b * p / total, text) for p, text in behaviour_reasons]
    if profile_reason and float(push.get("profile", 0.0)) > 0:
        candidates.append((float(push["profile"]), profile_reason))
    for component, text in (others or {}).items():
        if float(push.get(component, 0.0)) > 0:
            candidates.append((float(push[component]), text))
    candidates.sort(key=lambda c: c[0], reverse=True)
    return [text for _, text in candidates[:top]]


def risk_score(
    account_id: str, score: float, components: dict[str, float | None], reasons: list[str]
) -> RiskScore:
    """The fused result in the shared schema."""
    return RiskScore(account_id=account_id, score=score, components=components, reasons=reasons)
