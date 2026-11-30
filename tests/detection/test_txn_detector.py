"""aml-pipeline transaction detector as an account component, on made-up rows."""

import numpy as np
import pandas as pd

from mule_sop.detection.txn_detector import (
    DetectorSettings,
    account_scores_at,
    fit_detector,
    score_transactions,
    training_rows,
)

DAY = pd.Timestamp("2022-09-01")
S = DetectorSettings(window_days=7, validation_share=0.25, fit_days=6)


def per_txn() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n = 3_000
    x = rng.normal(size=n)
    return pd.DataFrame(
        {
            "ts": DAY + pd.to_timedelta(np.sort(rng.uniform(0, 8, n)), unit="D"),
            "from_acct": [f"B/{i % 50}" for i in range(n)],
            "to_acct": [f"B/{(i * 7) % 50}" for i in range(n)],
            "is_laundering": (x > 1.8).astype(int),
            "synthetic": [i % 10 == 0 for i in range(n)],
            "f": x,
            "g": rng.normal(size=n),
        }
    )


def test_training_rows_are_time_only() -> None:
    t = per_txn()
    rows = training_rows(t, DAY + pd.Timedelta(days=5))
    assert (t.loc[rows, "ts"] < DAY + pd.Timedelta(days=5)).all() and rows.sum() > 0


def test_account_scores_ignore_the_training_period() -> None:
    scored = pd.DataFrame(
        {"ts": [DAY, DAY + pd.Timedelta(days=5)], "from_acct": ["A", "A"], "to_acct": ["X", "Y"],
         "score": [0.9, 0.2]}
    )  # fmt: skip
    out = account_scores_at(
        scored, pd.Index(["A"]), DAY + pd.Timedelta(days=6), 7, DAY + pd.Timedelta(days=4)
    )
    assert out.loc["A", "transaction_max"] == 0.2  # the day-0 txn was training data


def test_detector_learns_and_accounts_get_max_and_mean() -> None:
    t = per_txn()
    detector = fit_detector(t, training_rows(t, DAY + pd.Timedelta(days=6)), ["f", "g"], S)
    scored = score_transactions(detector, t, ["f", "g"])
    assert scored.loc[t["is_laundering"] == 1, "score"].mean() > scored["score"].mean()
    out = account_scores_at(scored, pd.Index(["B/1", "NONE"]), DAY + pd.Timedelta(days=8), 7)
    assert out.loc["B/1", "transaction_max"] >= out.loc["B/1", "transaction_mean"] > 0
    assert out.loc["NONE"].tolist() == [0.0, 0.0]
