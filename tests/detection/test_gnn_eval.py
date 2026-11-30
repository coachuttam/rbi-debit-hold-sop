"""GNN in IBM-track fusion (ADR-044): feature, combination, weight choice, overlap."""

import numpy as np
import pandas as pd
import pytest

from mule_sop.detection.gnn_eval import choose_weight, gnn_z, logit, overlap, score_with
from mule_sop.detection.params import GnnFusionSettings

D1, D2 = pd.Timestamp("2022-09-10"), pd.Timestamp("2022-09-11")
S = GnnFusionSettings(
    scores_file="x",
    column="gnn_score",
    tuning_seeds=[1],
    test_seeds=[2],
    weight_grid=[0, 1, 2],
    tune_budget=0.5,
)


def test_gnn_z_standardises_per_date_and_zeros_missing() -> None:
    rows = pd.DataFrame({"account_id": ["a", "b", "c", "a"], "score_date": [D1, D1, D1, D2]})
    gnn = pd.DataFrame(
        {"account_id": ["a", "b", "a"], "score_date": [D1, D1, D2], "gnn_score": [0.9, 0.1, 0.5]}
    )
    z, coverage = gnn_z(rows, gnn, "gnn_score")
    assert coverage == pytest.approx(0.75)
    assert z[0] > 0 > z[1] and z[2] == 0.0  # c has no score on D1
    assert z[3] == 0.0  # one value on D2: std undefined -> neutral
    assert z[0] == pytest.approx(-z[1])


def test_score_with_adds_weighted_z_on_the_log_odds_scale() -> None:
    rows = pd.DataFrame({"fused_score": [0.5, 0.2]})
    out = score_with(rows, np.array([1.0, -1.0]), 2.0)
    assert out["score"].tolist() == pytest.approx([2.0, logit(np.array([0.2]))[0] - 2.0])


def _panel(mule_z: float) -> tuple[pd.DataFrame, np.ndarray, pd.Series]:
    rows = pd.DataFrame(
        {
            "account_id": ["m", "n"],
            "score_date": [D1, D1],
            "fused_score": [0.4, 0.6],  # without GNN the normal account ranks first
            "label": ["mule", "normal"],
            "role": ["", ""],
            "variant": ["ibm", ""],
            "occupation": ["", ""],
            "open_date": [pd.Timestamp("2022-01-01")] * 2,
        }
    )
    return rows, np.array([mule_z, -mule_z]), pd.Series(dtype="datetime64[ns]")


def test_choose_weight_picks_best_recall_and_smaller_weight_on_ties() -> None:
    w, curve = choose_weight([_panel(1.0)], S)  # w=1 and w=2 both lift the mule to the top
    assert curve[0] == 0.0 and curve[1] == 1.0 and curve[2] == 1.0
    assert w == 1
    w0, _ = choose_weight([_panel(0.0)], S)  # GNN carries nothing: every w ties -> 0
    assert w0 == 0


def test_overlap_counts_shared_accounts_mules_and_training_labels() -> None:
    tune = pd.DataFrame({"account_id": ["a", "m1"], "label": ["normal", "mule"]})
    test = pd.DataFrame(
        {"account_id": ["a", "b", "m1", "m2"], "label": ["normal"] * 2 + ["mule"] * 2}
    )
    o = overlap({1: tune, 2: test}, S, seen={"m2"})["2"]
    assert o["accounts_in_tuning_seeds"] == 0.5
    assert o["mules_in_tuning_seeds"] == 0.5
    assert o["mules_with_gnn_training_labels"] == 0.5
