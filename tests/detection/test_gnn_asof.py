"""Step 8a GNN export helpers (ADR-044): as-of cuts and account aggregation, no torch."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "gnn_export_hi_small", ROOT / "notebooks/vendor/gnn_export_hi_small.py"
)
assert _spec and _spec.loader
gx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gx)
DAY = gx.SECONDS_PER_DAY


def test_asof_cut_keeps_only_edges_before_the_score_date() -> None:
    seconds = np.array([0, DAY * 8, DAY * 8 + 5, DAY * 9 - 1, DAY * 9, DAY * 10 + 3])
    assert gx.asof_cut(seconds, 9) == 4  # the edge at exactly midnight of day 9 is excluded
    assert gx.asof_seeds(seconds, 9) == (1, 4)  # test period starts on day 8
    assert gx.asof_seeds(seconds, 10) == (1, 5)


def test_asof_cut_rejects_unsorted_edges_and_empty_seed_sets() -> None:
    with pytest.raises(ValueError):
        gx.asof_cut(np.array([5, 1]), 9)
    with pytest.raises(ValueError):
        gx.asof_seeds(np.array([0, DAY]), 9)  # no test-period edges


def test_aggregate_is_past_only_test_period_only_both_ends() -> None:
    raw = pd.DataFrame(
        {
            "transaction_id": [0, 1, 2, 3],
            "ts": pd.to_datetime(
                ["2022-09-08 23:00", "2022-09-09 10:00", "2022-09-09 12:00", "2022-09-10 08:00"]
            ),
            "from_acct": ["A", "A", "B", "A"],
            "to_acct": ["X", "B", "X", "B"],
        }
    )
    edges = pd.DataFrame(
        {
            "transaction_id": [0, 1, 2, 1, 2, 3],
            "score": [0.99, 0.2, 0.6, 0.3, 0.5, 0.9],
            "score_day": [9, 9, 9, 10, 10, 10],
        }
    )
    out = gx.aggregate_accounts(edges, raw, "2022-09-01", window_days=7)
    by = out.set_index(["account_id", out["score_date"].dt.strftime("%m-%d")])
    # txn 0 (validation day) never counts; txn 3 (09-10) only from score date 09-11
    assert by.loc[("A", "09-10"), "gnn_score"] == pytest.approx(0.2)
    assert by.loc[("B", "09-10"), "gnn_scored_txns"] == 2
    assert by.loc[("B", "09-11"), "gnn_score"] == pytest.approx(0.9)
    assert by.loc[("A", "09-11"), "gnn_score_mean"] == pytest.approx(0.6)
    assert by.loc[("X", "09-10"), "gnn_score"] == pytest.approx(0.6)
    assert set(out["score_date"].dt.strftime("%m-%d")) == {"09-10", "09-11"}
