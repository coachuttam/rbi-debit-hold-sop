"""aml-pipeline features at account level, on made-up transactions."""

from pathlib import Path

import pandas as pd
import pytest

from mule_sop.detection.params import load_detection_params
from mule_sop.detection.reused import reused_features_at, transaction_features

CONFIG = Path(__file__).resolve().parents[2] / "configs/detection.yaml"
DAY = pd.Timestamp("2022-09-01")


def at(day: float) -> pd.Timestamp:
    return DAY + pd.Timedelta(days=day)


@pytest.fixture(scope="module")
def txns() -> pd.DataFrame:
    """HUB gathers from 6 payers then pays 3 accounts; B/1 is an IBM-style id."""
    rows = [(at(1 + i / 10), f"P{i}", "HUB", 100.0) for i in range(6)]
    rows += [(at(2 + i / 10), "HUB", f"Q{i}", 150.0) for i in range(3)]
    rows += [(at(1), "B/1", "B/2", 50.0), (at(5), "B/1", "B/2", 60.0)]
    return pd.DataFrame(rows, columns=["ts", "from_acct", "to_acct", "amount"])


def test_hub_and_fan_in_from_typology_rules(txns: pd.DataFrame) -> None:
    s = load_detection_params(CONFIG).reused
    per_txn = transaction_features(txns, s)
    ids = pd.Index(["HUB", "B/2", "NONE"])
    f = reused_features_at(per_txn, txns, ids, at(3), s)
    assert f.loc["HUB", "hub_payers"] == 6 and f.loc["HUB", "hub_payees"] == 3
    assert f.loc["HUB", "is_hub"] == 1.0
    assert f.loc["HUB", "receiver_new_senders_7d"] >= 5  # many new senders
    assert (f.loc["NONE"] == 0).all()  # no activity -> zeros


def test_reused_features_are_past_only(txns: pd.DataFrame) -> None:
    s = load_detection_params(CONFIG).reused
    per_txn = transaction_features(txns, s)
    early = reused_features_at(per_txn, txns, pd.Index(["B/2"]), at(2), s)
    late = reused_features_at(per_txn, txns, pd.Index(["B/2"]), at(6), s)
    assert early.loc["B/2", "receiver_in_degree"] == late.loc["B/2", "receiver_in_degree"]
    assert early.loc["B/2", "receiver_received_7d"] < late.loc["B/2", "receiver_received_7d"]


def test_no_format_currency_or_bank_columns(txns: pd.DataFrame) -> None:
    s = load_detection_params(CONFIG).reused
    cols = transaction_features(txns, s).columns
    assert not any(k in c for c in cols for k in ("format", "currency", "cross_bank"))
