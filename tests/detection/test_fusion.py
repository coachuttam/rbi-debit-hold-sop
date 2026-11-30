"""Fusion on made-up component scores."""

import numpy as np
import pandas as pd
import pytest

from mule_sop.detection.fusion import (
    FusionSettings,
    fit_fusion,
    fuse,
    fused_reasons,
    pushes,
    risk_score,
)

S = FusionSettings(
    components={"behaviour": True, "profile": True, "gnn": False, "onboarding": False},
    C=1.0,
    top_reasons=3,
)


@pytest.fixture(scope="module")
def scores() -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(0)
    y = (rng.random(400) < 0.2).astype(int)
    frame = pd.DataFrame(
        {
            "behaviour": y * 3 + rng.normal(size=400),
            "profile": y * 0.5 + rng.random(400) * 0.5,
            "gnn": np.nan,  # disabled, so a missing GNN score is never used
        }
    )
    return frame, y


def test_fusion_learns_and_ignores_disabled(scores: tuple) -> None:
    frame, y = scores
    model = fit_fusion(frame, y, S, seed=0)
    p = fuse(model, frame, S)
    assert p[y == 1].mean() > p[y == 0].mean() + 0.3
    assert list(pushes(model, frame, S).columns) == ["behaviour", "profile"]


def test_enabled_component_must_be_present(scores: tuple) -> None:
    frame, y = scores
    on = S.model_copy(update={"components": {**S.components, "gnn": True}})
    with pytest.raises(ValueError, match="gnn"):
        fit_fusion(frame, y, on, seed=0)


def test_reasons_merge_components_by_push() -> None:
    push = pd.Series({"behaviour": 2.0, "profile": 1.5})
    behaviour = [(3.0, "B1"), (1.0, "B2"), (0.5, "B3")]
    got = fused_reasons(push, behaviour, "P", top=3)
    assert got == ["P", "B1", "B2"]  # B1 = 2.0 * 3/4.5 = 1.33 < profile 1.5
    assert fused_reasons(pd.Series({"behaviour": -1.0, "profile": 0.2}), behaviour, None, 3) == []


def test_risk_score_schema() -> None:
    r = risk_score("SIM-MULE0001", 0.87, {"behaviour": 2.1, "gnn": None}, ["P"])
    assert r.score == 0.87 and r.components["gnn"] is None


def test_other_component_reasons_rank_by_push() -> None:
    push = pd.Series({"behaviour": 0.5, "transaction_max": 2.0})
    got = fused_reasons(push, [(1.0, "B1")], None, 3, {"transaction_max": "T"})
    assert got == ["T", "B1"]
