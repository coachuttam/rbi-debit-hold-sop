"""Simulator tests on small made-up data (no real or local dataset needed)."""

from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from mule_sop.simulator.ibm import to_transactions
from mule_sop.simulator.params import SimulatorParams, load_params
from mule_sop.simulator.run import SimResult, simulate, write

CONFIG = Path(__file__).resolve().parents[2] / "configs/simulator.yaml"
JITTER = pd.Timedelta(minutes=30)


def made_up_ibm() -> pd.DataFrame:
    """Six fake IBM-format rows; B/2 receives and forwards laundering money."""
    return pd.DataFrame(
        {
            "edge_id": range(6),
            "timestamp": pd.to_datetime(["2022-09-01 00:10"] * 3 + ["2022-09-01 05:00"] * 3),
            "from_bank": ["B", "B", "C", "B", "C", "C"],
            "from_account": ["1", "2", "3", "1", "3", "4"],
            "to_bank": ["B", "C", "C", "B", "B", "B"],
            "to_account": ["2", "3", "4", "2", "1", "1"],
            "amount_paid": [100.0, 90.0, 50.0, 10.0, 20.0, 30.0],
            "payment_format": ["ACH"] * 6,
            "is_laundering": [1, 1, 0, 0, 0, 0],
        }
    )


def small_params() -> SimulatorParams:
    params = load_params(CONFIG)
    params.mules.n_rings = 3
    params.lookalikes.students.count = 3
    params.lookalikes.merchants.count = 3
    params.lookalikes.salary.count = 3
    params.noise.dormant_then_active.count = 2
    params.noise.synthetic_normals.count = 60
    params.noise.synthetic_normals.counterparties = 20
    params.noise.synthetic_normals.collector_share = 0.2
    return params


START, SPAN = pd.Timestamp("2022-09-01"), 10.0


@pytest.fixture(scope="module")
def result() -> SimResult:
    params = small_params()
    params.mules.n_rings = 6  # enough rings for both variants at seed 42
    return simulate(to_transactions(made_up_ibm()), params, START, SPAN)


def test_ibm_mapping() -> None:
    txns = to_transactions(made_up_ibm())
    assert txns.loc[0, ["txn_id", "from_acct", "to_acct"]].tolist() == ["IBM-0", "B/1", "B/2"]
    assert not txns["synthetic"].any()


def test_reproducible() -> None:
    base = to_transactions(made_up_ibm())
    first, second = simulate(base, small_params()), simulate(base, small_params())
    for name in ("accounts", "transactions", "labels", "police_requests"):
        pd.testing.assert_frame_equal(getattr(first, name), getattr(second, name))


def test_synthetic_flags_and_ids(result: SimResult) -> None:
    sim = result.transactions[result.transactions["synthetic"]]
    assert sim["txn_id"].str.startswith("SIM-").all()
    assert result.accounts["synthetic"].all()
    assert result.police_requests["synthetic"].all()


def test_every_account_has_attributes_and_label(result: SimResult) -> None:
    ids = set(result.transactions["from_acct"]) | set(result.transactions["to_acct"])
    assert ids == set(result.accounts["account_id"]) == set(result.labels["account_id"])
    assert (result.accounts["declared_income"] > 0).all()


def test_mule_lifecycle(result: SimResult) -> None:
    txns, accounts = result.transactions, result.accounts.set_index("account_id")
    mules = result.labels.query("role == 'mule'").set_index("account_id")["variant"]
    min_quiet = pd.Timedelta(days=small_params().mules.quiet_period_days[0])
    assert set(mules) == {"fast", "slow_drain"}
    for mule, variant in mules.items():
        credits, debits = txns[txns["to_acct"] == mule], txns[txns["from_acct"] == mule]
        assert credits["ts"].min() >= accounts.loc[mule, "open_date"] + min_quiet - JITTER
        assert credits["from_acct"].nunique() >= 8  # fan-in from many senders
        gap = debits["ts"].min() - credits["ts"].max()
        if variant == "fast":
            assert pd.Timedelta(0) <= gap <= pd.Timedelta(hours=24) + 2 * JITTER
        else:  # slow_drain: several debits spread over days
            assert len(debits) >= 3 and gap >= pd.Timedelta(hours=1) - 2 * JITTER
            assert debits["ts"].max() - debits["ts"].min() <= pd.Timedelta(days=7)
        drained = debits["amount"].sum() / credits["amount"].sum()
        assert 0.89 <= drained <= 1.001


def test_ring_activity_lands_in_data_span(result: SimResult) -> None:
    labels = result.labels.set_index("account_id")
    mules = labels.query("role == 'mule'").index
    first = result.transactions[result.transactions["to_acct"].isin(mules)]["ts"].min()
    assert START - JITTER <= first <= START + pd.Timedelta(days=SPAN)
    assert labels.loc[mules, "ring_id"].notna().all()
    assert (labels.dropna(subset=["ring_id"]).groupby("ring_id")["variant"].nunique() == 1).all()


def test_old_mule_accounts_and_new_lookalikes() -> None:
    params = small_params()
    params.mules.old_account_share = 1.0
    params.lookalikes.new_account_share = 1.0
    r = simulate(to_transactions(made_up_ibm()), params, START, SPAN)
    a = r.accounts.merge(r.labels, on="account_id").set_index("account_id")
    age = (START - a["open_date"]).dt.days
    assert (age[a["role"] == "mule"] >= 365 - SPAN).all()  # old dormant accounts
    new = a["role"].isin(["student", "merchant"])
    assert (age[new] <= 14).all()  # opened just before or inside the span
    for acct in a.index[new]:
        t = r.transactions
        assert t.loc[(t["from_acct"] == acct) | (t["to_acct"] == acct), "ts"].min() >= (
            a.loc[acct, "open_date"] - JITTER
        )


def test_rings_share_devices(result: SimResult) -> None:
    members = result.labels.dropna(subset=["ring_id"]).merge(result.accounts, on="account_id")
    shared = members.groupby("ring_id")["device_id"].agg(lambda d: d.value_counts().max())
    assert (shared >= 2).all()


def test_lookalikes_and_ibm_mule_labels(result: SimResult) -> None:
    roles = result.labels.set_index("account_id")
    counts = roles.query("label == 'genuine_lookalike'")["role"].value_counts()
    assert counts.to_dict() == {"student": 3, "merchant": 3, "salary": 3}
    assert roles.loc["B/2", "label"] == "mule"  # receives and forwards IBM laundering money
    assert roles.loc["C/4", "label"] == "normal"


def test_police_requests_point_at_victim_credits(result: SimResult) -> None:
    req = result.police_requests
    assert len(req) >= 3
    txns = result.transactions.set_index("txn_id").loc[req["txn_id"]]
    assert (txns["from_acct"].to_numpy() == req["victim_acct"].to_numpy()).all()
    assert (txns["amount"].round(2).to_numpy() == req["reported_amount"].to_numpy()).all()
    assert (req["received_ts"] > req["txn_ts"]).all()


def test_write_parquet(result: SimResult, tmp_path: Path) -> None:
    write(result, tmp_path)
    back = pd.read_parquet(tmp_path / "labels.parquet")
    pd.testing.assert_frame_equal(back, result.labels)


def test_range_must_be_ordered() -> None:
    raw = small_params().model_dump()
    raw["mules"]["ring_size"] = (6, 3)
    with pytest.raises(ValidationError):
        SimulatorParams.model_validate(raw)


def test_synthetic_normals_use_mule_channels_and_some_collect(result: SimResult) -> None:
    labels = result.labels.set_index("account_id")
    customers = labels.index[labels["role"] == "customer_sim"]
    assert len(customers) > 50 and (labels.loc[customers, "label"] == "normal").all()
    t = result.transactions
    theirs = t[t["to_acct"].isin(customers) | t["from_acct"].isin(customers)]
    assert set(theirs["channel"]) == {"UPI", "IMPS", "NEFT"}
    senders = theirs.groupby("to_acct")["from_acct"].nunique()
    assert (senders.reindex(customers).fillna(0) >= 4).any()  # collectors: many senders
