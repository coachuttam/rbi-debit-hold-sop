"""B: credits against declared income and occupation, with one plain sentence (ADR-020).

`excess` = monthly credit rate / (occupation allowance x declared monthly income).
Score = 1 - exp(-(excess - 1)) above 1, else 0. A reason is written only when the
credits exceed what the profile allows.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

OCCUPATION_TEXT = {
    "salaried": "a salaried employee",
    "self_employed": "a self-employed person",
    "student": "a student",
    "homemaker": "a homemaker",
    "retired": "a retired person",
}


class ProfileSettings(BaseModel):
    window_days: int = Field(gt=0)
    allowance: dict[str, float]
    default_allowance: float = Field(gt=0)


def _sentence(credits: float, window: int, monthly: float, occupation: str) -> str:
    who = OCCUPATION_TEXT.get(occupation, "this customer")
    return (
        f"Credits of {credits:,.0f} in the last {window} days are "
        f"{credits / monthly:.1f} times the declared monthly income ({monthly:,.0f}) "
        f"for {who}."
    )


def profile_check(
    features: pd.DataFrame, accounts: pd.DataFrame, s: ProfileSettings
) -> pd.DataFrame:
    """Score and reason per row of `features` (needs account_id, credit_sum_<w>d_asof)."""
    column = f"credit_sum_{s.window_days}d_asof"
    profile = accounts.set_index("account_id")[["occupation", "declared_income"]]
    joined = features[["account_id", column]].join(profile, on="account_id")
    credits = joined[column].astype(float)
    monthly = joined["declared_income"].astype(float) / 12
    allowance = joined["occupation"].map(s.allowance).fillna(s.default_allowance)
    rate = credits * 30 / s.window_days
    excess = (rate / (allowance * monthly)).where(monthly > 0, 0.0).fillna(0.0)
    score = 1 - np.exp(-np.clip(excess - 1, 0, None))
    reason = [
        _sentence(c, s.window_days, m, str(o)) if e > 1 else None
        for c, m, o, e in zip(credits, monthly, joined["occupation"], excess, strict=True)
    ]
    return pd.DataFrame(
        {"profile_score": score, "profile_excess": excess, "profile_reason": reason},
        index=features.index,
    )
