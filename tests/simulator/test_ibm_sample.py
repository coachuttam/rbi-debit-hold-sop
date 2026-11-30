"""Graph-aware IBM sample on a made-up CSV in IBM's raw format (ADR-016)."""

from pathlib import Path

import pandas as pd
import pytest

from mule_sop.simulator.ibm import choose_accounts, graph_sample, to_transactions
from mule_sop.simulator.params import SampleParams

HEADER = (
    "Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,"
    "Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
)
# (day, from, to, laundering). L1 -> L2 is laundering; H is a hub; X/Y only meet each other.
EDGES = [
    (1, "1/L1", "1/L2", 1),
    (1, "1/L2", "1/N1", 0),
    (2, "1/N1", "1/N2", 0),
    (3, "1/X", "1/Y", 0),
    (4, "1/X", "1/Y", 0),
    *[(d % 9 + 1, f"2/P{d}", "1/H", 0) for d in range(8)],
    (9, "1/L1", "1/H", 0),
]


@pytest.fixture()
def csv(tmp_path: Path) -> Path:
    rows = [
        f"2022/09/{day:02d} 10:00,{a.split('/')[0]},{a.split('/')[1]},"
        f"{b.split('/')[0]},{b.split('/')[1]},10.0,US Dollar,10.0,US Dollar,ACH,{bad}\n"
        for day, a, b, bad in EDGES
    ]
    path = tmp_path / "trans.csv"
    path.write_text(HEADER + "".join(rows))
    return path


PARAMS = SampleParams(laundering_share=0.5, hub_degree=5, pool_size=10, chunk_rows=4)


def test_sample_keeps_all_txns_of_chosen_accounts_over_all_days(csv: Path) -> None:
    frame = graph_sample(csv, {"1/L1", "1/L2"}, max_rows=100, params=PARAMS, seed=0)
    txns = to_transactions(frame)
    accounts = set(txns["from_acct"]) | set(txns["to_acct"])
    assert {"1/L1", "1/L2", "1/N1"} <= accounts
    assert txns["ts"].dt.day.nunique() > 1  # whole span, not the first rows
    assert frame.loc[frame["from_account"] == "L1", "is_laundering"].max() == 1
    # edge_id is the raw row number, so ids join with the GNN export
    raw = pd.read_csv(csv)
    assert (raw.iloc[frame["edge_id"]]["Amount Paid"].to_numpy() == 10.0).all()
    assert frame["edge_id"].is_unique


def test_hub_is_kept_as_endpoint_not_expanded() -> None:
    degree = pd.Series({"L": 1, "H": 9, "M": 1})
    chosen = choose_accounts(degree, ["L"], [], {"L": {"H", "M"}}, 100, PARAMS)
    assert chosen == {"L", "M"}  # L -> H rows are still kept, because L is chosen


def test_row_budget_is_respected_and_reproducible(csv: Path) -> None:
    a = graph_sample(csv, {"1/L1", "1/L2"}, max_rows=6, params=PARAMS, seed=1)
    b = graph_sample(csv, {"1/L1", "1/L2"}, max_rows=6, params=PARAMS, seed=1)
    assert len(a) <= 6
    pd.testing.assert_frame_equal(a, b)


def test_choose_accounts_spends_laundering_share_first() -> None:
    degree = pd.Series(1, index=["L1", "L2", "L3", "N1", "N2", "N3"])
    chosen = choose_accounts(degree, ["L1", "L2", "L3"], ["N1", "N2", "N3"], {}, 4, PARAMS)
    assert chosen == {"L1", "L2", "N1", "N2"}  # laundering capped at half of 4 rows


def test_choose_accounts_skips_seeds_over_budget() -> None:
    degree = pd.Series({"L": 1, "M": 1, "N": 1, "O": 5})
    chosen = choose_accounts(degree, ["L"], ["O", "N"], {"L": {"M"}}, 4, PARAMS)
    assert chosen == {"L", "M", "N"}
