"""Tracing ground truth from the simulator: taint pieces, conservation, depth (ADR-035)."""

from pathlib import Path

import pandas as pd
import pytest

from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import SimResult, simulate

CONFIG = Path(__file__).resolve().parents[2] / "configs/simulator.yaml"


@pytest.fixture(scope="module")
def sim() -> SimResult:
    p = load_params(CONFIG)
    p.mules.n_rings = 6
    for kind in (p.lookalikes.students, p.lookalikes.merchants, p.lookalikes.salary):
        kind.count = 5
    p.noise.dormant_then_active.count = 0
    p.noise.synthetic_normals.count = 50
    p.noise.synthetic_normals.counterparties = 20
    p.layering.hops = (4, 5)  # deep enough to reach hop 5+ at the merchants
    empty = pd.DataFrame(columns=TXN_COLUMNS)
    return simulate(empty, p, pd.Timestamp("2022-09-01"), 10.0)


def _joined(sim: SimResult) -> pd.DataFrame:
    return sim.taint.merge(sim.transactions, on="txn_id")


def test_taint_never_exceeds_the_transfer(sim: SimResult) -> None:
    per_txn = (
        _joined(sim).groupby("txn_id").agg(taint=("amount_x", "sum"), amount=("amount_y", "first"))
    )
    assert (per_txn["taint"] <= per_txn["amount"] + 0.01).all()


def test_taint_is_conserved_per_account_and_source(sim: SimResult) -> None:
    j = _joined(sim)
    into = j.groupby(["to_acct", "source_txn"])["amount_x"].sum()
    onward = j[j["txn_id"] != j["source_txn"]]  # the victim's own debit starts the taint
    out = onward.groupby(["from_acct", "source_txn"])["amount_x"].sum()
    out.index = out.index.set_names(into.index.names)
    over = out.sub(into.reindex(out.index).fillna(0.0))
    assert (over <= 0.01).all()  # nobody sends more of a victim's money than it received


def test_tainted_outflows_follow_tainted_inflows(sim: SimResult) -> None:
    j = _joined(sim)
    first_in = j.groupby("to_acct")["ts"].min()
    victims = set(j.loc[j["txn_id"] == j["source_txn"], "from_acct"])
    outs = j[~j["from_acct"].isin(victims)]
    assert (outs["ts"].to_numpy() > first_in.reindex(outs["from_acct"]).to_numpy()).all()


def test_genuine_merchants_receive_taint_deep_in_chains(sim: SimResult) -> None:
    j = _joined(sim)
    roles = sim.labels.set_index("account_id")["role"]
    hop = {}
    for _, row in j.sort_values("ts").iterrows():
        if row["txn_id"] == row["source_txn"]:
            hop[(row["to_acct"], row["source_txn"])] = 1
        else:
            prev = hop.get((row["from_acct"], row["source_txn"]), 1)
            key = (row["to_acct"], row["source_txn"])
            hop[key] = min(hop.get(key, 99), prev + 1)
    deep = [h for (acct, _), h in hop.items() if roles.get(acct) in ("merchant", "shop")]
    assert deep and max(deep) >= 5 and min(deep) >= 3
    labels = sim.labels.set_index("account_id")["label"]
    merchants = {a for (a, _) in hop if roles.get(a) in ("merchant", "shop")}
    assert all(labels[a] != "mule" for a in merchants)


def test_opening_balances(sim: SimResult) -> None:
    a = sim.accounts.merge(sim.labels, on="account_id").set_index("account_id")
    chain = a["role"].isin(["mule", "beneficiary", "layer"])
    assert (a.loc[chain, "opening_balance"] <= 2000).all()
    assert (a.loc[~chain, "opening_balance"] >= 0).all() and a["opening_balance"].notna().all()
