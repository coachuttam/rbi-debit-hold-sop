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
S = DetectorSettings(window_days=7, validation_share=0.25, fusion_share=0.5)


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


def test_training_rows_are_ibm_early_and_clean() -> None:
    t = per_txn()
    rows = training_rows(t, DAY + pd.Timedelta(days=5), {"B/3"})
    kept = t[rows]
    assert not kept["synthetic"].any() and (kept["ts"] < DAY + pd.Timedelta(days=5)).all()
    assert not ((kept["from_acct"] == "B/3") | (kept["to_acct"] == "B/3")).any()


def test_detector_learns_and_accounts_get_max_and_mean() -> None:
    t = per_txn()
    detector = fit_detector(t, training_rows(t, DAY + pd.Timedelta(days=6), set()), ["f", "g"], S)
    scored = score_transactions(detector, t, ["f", "g"])
    assert scored.loc[t["is_laundering"] == 1, "score"].mean() > scored["score"].mean()
    out = account_scores_at(scored, pd.Index(["B/1", "NONE"]), DAY + pd.Timedelta(days=8), 7)
    assert out.loc["B/1", "transaction_max"] >= out.loc["B/1", "transaction_mean"] > 0
    assert out.loc["NONE"].tolist() == [0.0, 0.0]
