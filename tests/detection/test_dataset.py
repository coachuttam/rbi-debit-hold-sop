"""Scoring panel and time + group split on a small simulated sample."""

from pathlib import Path

import pandas as pd
import pytest

from mule_sop.detection.dataset import assign_split, build_panel, feature_columns, score_dates
from mule_sop.detection.params import DetectionParams, load_detection_params
from mule_sop.simulator.params import load_params
from mule_sop.simulator.run import simulate

ROOT = Path(__file__).resolve().parents[2]
START, SPAN = pd.Timestamp("2022-09-01"), 10.0


@pytest.fixture(scope="module")
def params() -> DetectionParams:
    return load_detection_params(ROOT / "configs/detection.yaml")


@pytest.fixture(scope="module")
def panel(params: DetectionParams) -> pd.DataFrame:
    sp = load_params(ROOT / "configs/simulator.yaml")
    sp.mules.n_rings = 8
    for kind in (sp.lookalikes.students, sp.lookalikes.merchants, sp.lookalikes.salary):
        kind.count = 4
    sp.noise.dormant_then_active.count = 2
    empty = pd.DataFrame(columns=["txn_id", "ts", "from_acct", "to_acct", "amount", "channel",
                                  "is_laundering", "synthetic"])  # fmt: skip
    sim = simulate(empty, sp, START, SPAN)
    dates = score_dates(START, SPAN)
    built = build_panel(sim.transactions, sim.accounts, sim.labels, dates, params)
    return assign_split(built, dates, params.split, params.seed)


def test_one_row_per_active_account_and_date(panel: pd.DataFrame) -> None:
    assert not panel.duplicated(["account_id", "score_date"]).any()
    assert panel["score_date"].nunique() == 10
    assert panel["is_mule"].sum() > 0


def test_groups_never_cross_train_and_test(panel: pd.DataFrame) -> None:
    train = set(panel.loc[panel["split"] == "train", "group"])
    test = set(panel.loc[panel["split"] == "test", "group"])
    assert train and test and not train & test


def test_time_split_and_holdout_variant(panel: pd.DataFrame, params: DetectionParams) -> None:
    train, test = panel[panel["split"] == "train"], panel[panel["split"] == "test"]
    assert train["score_date"].max() < test["score_date"].min()
    assert not train["variant"].isin(params.split.holdout_variants).any()


def test_features_have_no_ids_or_labels(panel: pd.DataFrame) -> None:
    cols = feature_columns(panel)
    assert "credit_sum_14d_asof" in cols and "sender_new_partners_7d" in cols
    banned = ("id", "label", "mule", "variant", "ring", "profile", "device", "phone")
    assert not [c for c in cols if any(b in c for b in banned)]


def test_fusion_fold_is_a_share_of_train_groups_only(panel: pd.DataFrame) -> None:
    fold = panel[panel["fusion_fold"]]
    assert len(fold) and not fold["test_group"].any()
    train_groups = set(panel.loc[~panel["test_group"], "group"])
    assert 0 < fold["group"].nunique() < len(train_groups)


def test_detector_scores_are_not_behaviour_features(panel: pd.DataFrame) -> None:
    cols = feature_columns(panel.assign(transaction_max=0.0, transaction_mean=0.0))
    assert "transaction_max" not in cols and "fusion_fold" not in cols and "test_group" not in cols
