"""GNN in IBM-track fusion (ADR-044): feature, combination, weight choice, overlap."""

import numpy as np
import pandas as pd
import pytest

from mule_sop.detection.gnn_eval import (
    add_arms,
    bootstrap_gain,
    choose_weight,
    diagnose,
    gnn_z,
    logit,
    overlap,
    score_with,
    separation,
)
from mule_sop.detection.params import ConfirmSettings, GnnFusionSettings, PoweredSettings

D1, D2 = pd.Timestamp("2022-09-10"), pd.Timestamp("2022-09-11")
S = GnnFusionSettings(
    scores_file="x",
    column="gnn_score",
    tuning_seeds=[1],
    test_seeds=[2],
    weight_grid=[0, 1, 2],
    tune_budget=0.5,
    powered=PoweredSettings(
        test_seeds_from=2,
        test_seeds_to=2,
        weight=0.25,
        claim_budget=0.5,
        bootstrap_draws=10,
        bootstrap_seed=0,
    ),
    confirm=ConfirmSettings(
        test_seeds_from=3, test_seeds_to=3, claim_budget=0.5, bootstrap_draws=10, bootstrap_seed=0
    ),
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


def _rows() -> pd.DataFrame:
    # 2 mules (m1 learned, m2 not) + 8 normals on one date; GNN ranks m1 top, behaviour m2 top
    ids = ["m1", "m2", *[f"n{i}" for i in range(8)]]
    return pd.DataFrame(
        {
            "account_id": ids,
            "score_date": [D1] * 10,
            "label": ["mule", "mule", *["normal"] * 8],
            "gnn_score": [0.9, 0.1, *np.linspace(0.2, 0.5, 8)],
            "behaviour_score": [0.1, 0.9, *np.linspace(0.2, 0.5, 8)],
        }
    )


def test_separation_groups_leave_the_other_group_out() -> None:
    rows = _rows()
    learned = rows["account_id"] == "m1"
    s = separation(rows, learned, "gnn_score")
    assert s["positives"] == 1 and s["rows"] == 9  # m2 left out
    assert s["roc_auc"] == 1.0 and s["precision_at_100"] == pytest.approx(1 / 9)
    assert separation(rows, learned, "behaviour_score")["roc_auc"] == 0.0


def test_diagnose_counts_complementary_top_mules() -> None:
    out = diagnose(_rows(), seen={"m1"}, budget=0.1)  # top 1 row per date
    top = out["top"]["all mules"]
    assert (top["gnn_only"], top["behaviour_only"], top["both"]) == (1, 1, 0)
    assert out["top"]["mules with GNN training labels"]["gnn_top"] == 1
    assert out["top"]["mules without"]["behaviour_top"] == 1
    assert -1.0 <= out["spearman"]["all rows"] <= 1.0


def test_add_arms_neutral_when_gnn_missing_and_rank_average_in_unit_range() -> None:
    rows = pd.DataFrame(
        {
            "account_id": ["a", "b", "c"],
            "score_date": [D1] * 3,
            "fused_score": [0.5, 0.5, 0.5],
            "behaviour_score": [1.0, 2.0, 3.0],
        }
    )
    gnn = pd.DataFrame({"account_id": ["a", "b"], "score_date": [D1, D1], "gnn_score": [0.9, 0.1]})
    out = add_arms(rows, gnn, "gnn_score", 0.25)
    assert out.loc[2, "score_a"] == pytest.approx(0.0)  # c: no GNN -> z = 0, logit(0.5) = 0
    assert out.loc[0, "score_a"] > 0 > out.loc[1, "score_a"]
    assert out.loc[2, "score_b"] == pytest.approx((1.0 + 0.5) / 2)  # top behaviour, neutral GNN
    assert out["score_b"].between(0, 1).all()
    assert out.loc[2, "score_c"] == pytest.approx((2 / 3 + 0.5) / 2)  # tied fused, neutral GNN
    assert out.loc[0, "score_c"] > out.loc[1, "score_c"]  # same fused rank, higher GNN wins


def test_bootstrap_gain_clusters_accounts_and_brackets_the_point_estimate() -> None:
    units = pd.DataFrame(
        {
            "account_id": [f"m{i}" for i in range(40)] + ["m0"],  # m0 appears in two seeds
            "behaviour": [False] * 41,
            "a_fused_gnn": [i % 4 == 0 for i in range(40)] + [True],
        }
    )
    gain, lo, hi = bootstrap_gain(units, "a_fused_gnn", 2000, 0)
    assert gain == pytest.approx(11 / 41)
    assert 0 < lo < gain < hi
    flat = units.assign(a_fused_gnn=False)
    assert bootstrap_gain(flat, "a_fused_gnn", 500, 0) == (0.0, 0.0, 0.0)
    vs = units.assign(fused_no_gnn=units["a_fused_gnn"], behaviour=True)
    assert bootstrap_gain(vs, "a_fused_gnn", 500, 0, baseline="fused_no_gnn") == (0.0, 0.0, 0.0)
