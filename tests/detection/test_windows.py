"""Account window features on made-up transactions."""

from pathlib import Path

import pandas as pd
import pytest

from mule_sop.detection.params import load_detection_params
from mule_sop.detection.windows import (
    WindowParams,
    account_window_features,
    asof_window_features,
    features_at,
)

OPEN = pd.Timestamp("2026-01-01")


def at(days: float, hour: int = 12) -> pd.Timestamp:
    return OPEN + pd.Timedelta(days=days) + pd.Timedelta(hours=hour)


@pytest.fixture
def features() -> pd.DataFrame:
    accounts = pd.DataFrame(
        {"account_id": ["A", "Q"], "open_date": [OPEN, OPEN]}  # Q never transacts
    )
    txns = pd.DataFrame(
        [
            (at(-3), "X", "A", 999.0),  # before opening: ignored
            (at(1, hour=2), "X", "A", 5_000.0),  # night, round
            (at(2), "Y", "A", 15_000.0),  # first big credit, round
            (at(3), "A", "Z", 18_000.0),
            (at(10), "Y", "A", 1_234.5),
            (at(40), "A", "Z", 1_000.0),
        ],
        columns=["ts", "from_acct", "to_acct", "amount"],
    )
    return account_window_features(txns, accounts).set_index("account_id")


def test_seven_day_window(features: pd.DataFrame) -> None:
    a = features.loc["A"]
    assert a["credit_count_7d"] == 2 and a["credit_sum_7d"] == 20_000
    assert a["debit_count_7d"] == 1 and a["debit_sum_7d"] == 18_000
    assert a["unique_senders_7d"] == 2 and a["unique_receivers_7d"] == 1
    assert a["pass_through_ratio_7d"] == pytest.approx(0.9)
    assert a["round_credit_share_7d"] == 1.0
    assert a["night_share_7d"] == pytest.approx(1 / 3)


def test_longer_windows_include_later_txns(features: pd.DataFrame) -> None:
    a = features.loc["A"]
    assert a["credit_count_30d"] == 3 and a["debit_count_30d"] == 1
    assert a["debit_count_90d"] == 2 and a["debit_sum_90d"] == 19_000


def test_days_to_first_credits(features: pd.DataFrame) -> None:
    assert features.loc["A", "days_to_first_credit"] == pytest.approx(1 + 2 / 24)
    assert features.loc["A", "days_to_first_big_credit"] == pytest.approx(2.5)


def test_inactive_account_gets_zeros(features: pd.DataFrame) -> None:
    q = features.loc["Q"]
    assert q["credit_count_90d"] == 0 and q["pass_through_ratio_90d"] == 0
    assert pd.isna(q["days_to_first_credit"])


def _txns() -> pd.DataFrame:
    return pd.DataFrame(
        [
            (at(1), "X", "A", 5_000.0),
            (at(2), "Y", "A", 15_000.0),
            (at(3), "A", "Z", 18_000.0),
            (at(6), "Y", "A", 2_000.0),
        ],
        columns=["ts", "from_acct", "to_acct", "amount"],
    )


ACCOUNTS = pd.DataFrame({"account_id": ["A"], "open_date": [OPEN]})
PARAMS = WindowParams(windows=(1, 3, 7, 14), asof_windows=(1, 3, 7, 14))


def test_open_date_windows_stop_at_score_date() -> None:
    """No look-ahead: a txn after the score date never counts, even inside the window."""
    f = account_window_features(_txns(), ACCOUNTS, PARAMS, score_date=at(4, hour=0))
    row = f.set_index("account_id").loc["A"]
    assert row["credit_count_14d"] == 2  # the day-6 credit is after the score date
    assert row["debit_sum_7d"] == 18_000


def test_asof_windows_count_days_before_score_date() -> None:
    f = asof_window_features(_txns(), ACCOUNTS, at(7, hour=0), PARAMS).set_index("account_id")
    row = f.loc["A"]
    assert row["credit_count_1d_asof"] == 1  # day 6 credit only
    assert row["credit_count_3d_asof"] == 1  # day 3 is a debit; day 2 is 4.5 days back
    assert row["debit_sum_7d_asof"] == 18_000 and row["credit_count_7d_asof"] == 3
    assert row["account_age_days"] == 7.0


def test_features_at_has_both_sets_and_no_id_columns() -> None:
    f = features_at(_txns(), ACCOUNTS, at(7, hour=0), PARAMS)
    cols = set(f.columns)
    assert {"credit_sum_14d", "credit_sum_14d_asof", "account_age_days"} <= cols
    assert not any("device" in c or "phone" in c for c in cols)


def test_window_lengths_come_from_config() -> None:
    p = load_detection_params(Path(__file__).resolve().parents[2] / "configs/detection.yaml")
    assert p.windows.to_params().windows == (1, 3, 7, 14)
    assert p.windows.to_params().asof_windows == (1, 3, 7, 14)
