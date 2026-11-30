"""Daily scoring panel and the time + group split (ADR-021).

One row per (account, score date) for accounts active in the `active_days` before
the date. Features: both window sets, reused aml-pipeline features and the profile
check, all from transactions before the score date. Groups are `ring_id` for ring
members and the account itself otherwise; a group is train or test for good, and
held-out mule variants are always test.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mule_sop.detection.params import DetectionParams, SplitSettings
from mule_sop.detection.reused import reused_features_at, transaction_features
from mule_sop.detection.windows import features_at
from mule_sop.profile.check import profile_check
from mule_sop.schemas import Label

META = [
    "account_id",
    "score_date",
    "label",
    "role",
    "variant",
    "ring_id",
    "occupation",
    "open_date",
    "is_mule",
    "group",
    "split",
    "test_group",
    "fusion_fold",
]
COMPONENTS = [
    "profile_score",
    "profile_excess",
    "profile_reason",
    "transaction_max",
    "transaction_mean",
]
NOT_FEATURES = [*META, *COMPONENTS]


def score_dates(start: pd.Timestamp, span_days: float) -> list[pd.Timestamp]:
    """Midnight of each day after the first, through the end of the span."""
    return [start + pd.Timedelta(days=k) for k in range(1, int(np.ceil(span_days)) + 1)]


def _active(txns: pd.DataFrame, day: pd.Timestamp, active_days: float) -> pd.Index:
    recent = txns[(txns["ts"] >= day - pd.Timedelta(days=active_days)) & (txns["ts"] < day)]
    ids: pd.Index = pd.Index(pd.unique(pd.concat([recent["from_acct"], recent["to_acct"]])))
    return ids


def build_panel(
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    labels: pd.DataFrame,
    dates: list[pd.Timestamp],
    params: DetectionParams,
    per_txn: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Features for every active account on every score date, plus label columns.

    `per_txn` is `reused.transaction_features(txns)`; computed here when not given.
    """
    wp = params.windows.to_params()
    if per_txn is None:
        per_txn = transaction_features(txns, params.reused)
    frames = []
    for day in dates:
        ids = _active(txns, day, params.panel.active_days)
        subset = accounts[accounts["account_id"].isin(ids)]
        f = features_at(txns, subset, day, wp)
        reused = reused_features_at(per_txn, txns, pd.Index(f["account_id"]), day, params.reused)
        f = f.join(reused, on="account_id")
        frames.append(pd.concat([f, profile_check(f, accounts, params.profile)], axis=1))
    panel = pd.concat(frames, ignore_index=True)
    info = accounts[["account_id", "occupation", "open_date"]].merge(labels, on="account_id")
    panel = panel.merge(info, on="account_id", how="left", validate="many_to_one")
    panel["is_mule"] = (panel["label"] == Label.MULE.value).astype(int)
    panel["group"] = panel["ring_id"].fillna(panel["account_id"]).astype(str)
    return panel


def assign_split(
    panel: pd.DataFrame,
    dates: list[pd.Timestamp],
    s: SplitSettings,
    seed: int,
    fusion_share: float = 0.5,
) -> pd.DataFrame:
    """`split` = train (early date, train group), test (late date, test group) or unused.

    Also `test_group`, and `fusion_fold`: a seeded `fusion_share` of the train groups whose
    transactions the transaction detector never trains on; fusion fits on them (ADR-030).
    """
    groups = np.array(sorted(panel["group"].unique()))
    rng = np.random.default_rng(seed)
    test_groups = set(groups[rng.random(len(groups)) < s.test_group_share])
    held = panel.loc[panel["variant"].isin(s.holdout_variants), "group"]
    test_groups |= set(held)
    in_test_group = panel["group"].isin(test_groups)
    late = panel["score_date"] >= dates[s.train_days]
    split = np.where(
        ~late & ~in_test_group, "train", np.where(late & in_test_group, "test", "unused")
    )
    train_groups = np.array(sorted(set(groups) - test_groups))
    fold = set(train_groups[rng.random(len(train_groups)) < fusion_share])
    return panel.assign(
        split=split, test_group=in_test_group, fusion_fold=panel["group"].isin(fold)
    )


def feature_columns(panel: pd.DataFrame) -> list[str]:
    """Model inputs: every numeric column that is not a label, id or profile output."""
    return [
        c
        for c in panel.columns
        if c not in NOT_FEATURES and pd.api.types.is_numeric_dtype(panel[c])
    ]
