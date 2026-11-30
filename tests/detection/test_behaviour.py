"""Behaviour model and SHAP reasons on made-up features."""

import numpy as np
import pandas as pd
import pytest

from mule_sop.detection.behaviour import (
    BehaviourSettings,
    contributions,
    logit,
    out_of_fold,
    top_reasons,
    train,
)
from mule_sop.detection.reasons import plain_reason, reason_text

S = BehaviourSettings(
    n_estimators=50, learning_rate=0.1, num_leaves=7, min_child_samples=5,
    subsample=1.0, colsample_bytree=1.0, folds=3, top_reasons=3,
)  # fmt: skip


@pytest.fixture(scope="module")
def data() -> tuple[pd.DataFrame, np.ndarray, pd.Series]:
    rng = np.random.default_rng(0)
    n = 600
    x = pd.DataFrame(
        {"unique_senders_3d_asof": rng.integers(0, 30, n), "night_share_7d": rng.random(n)}
    )
    y = (x["unique_senders_3d_asof"] > 20).to_numpy().astype(int)
    groups = pd.Series(np.arange(n) // 4).astype(str)
    return x, y, groups


def test_model_ranks_signal_and_shap_adds_up(data: tuple) -> None:
    x, y, _ = data
    model = train(x, y, S, seed=1)
    raw = logit(model, x)
    assert raw[y == 1].mean() > raw[y == 0].mean() + 2
    shap = contributions(model, x)
    bias = np.asarray(model.predict(x, pred_contrib=True))[:, -1]
    np.testing.assert_allclose(shap.sum(axis=1) + bias, raw, rtol=1e-6, atol=1e-6)
    assert shap["unique_senders_3d_asof"].abs().mean() > shap["night_share_7d"].abs().mean()


def test_out_of_fold_is_reproducible_and_separates(data: tuple) -> None:
    x, y, groups = data
    a, b = out_of_fold(x, y, groups, S, seed=1), out_of_fold(x, y, groups, S, seed=1)
    np.testing.assert_array_equal(a, b)
    assert a[y == 1].mean() > a[y == 0].mean()


def test_reason_sentences() -> None:
    assert reason_text("credit_count_3d_asof", 4) == "4 incoming payments in the last 3 days"
    assert reason_text("pass_through_ratio_7d", 0.97) == (
        "97% of the money received was sent on in the first 7 days after opening"
    )
    assert "new" in reason_text("sender_new_partners_7d", 5.0)  # aml-pipeline wording
    assert plain_reason("hub_payers", 12, 1.234) == (
        "12 different accounts paid in over the last few days (raises the score by 1.2)."
    )


def test_top_reasons_keep_only_raising_features() -> None:
    shap = pd.Series({"hub_payers": 1.5, "night_share_7d": -0.4, "account_age_days": 0.3})
    values = pd.Series({"hub_payers": 9.0, "night_share_7d": 0.1, "account_age_days": 12.0})
    got = top_reasons(shap, values, 3)
    assert [p for p, _ in got] == [1.5, 0.3]
    assert got[1][1].startswith("The account is 12 days old")
