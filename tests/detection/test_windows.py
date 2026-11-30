"""Account window features on made-up transactions."""

import pandas as pd
import pytest

from mule_sop.detection.windows import account_window_features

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
