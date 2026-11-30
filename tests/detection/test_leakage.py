"""Leakage probe on made-up panels."""

import numpy as np
import pandas as pd

from mule_sop.detection.leakage import construction_probe, is_simulated, provenance_probe


def panel(leak: bool) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n = 2_000
    ids = [f"B/{i}" if i % 2 else f"SIM-CUS{i}" for i in range(n)]
    sim = is_simulated(pd.Series(ids))
    signal = sim + rng.normal(0, 0.1, n) if leak else rng.normal(size=n)
    return pd.DataFrame(
        {"account_id": ids, "label": "normal", "f": signal, "g": rng.normal(size=n)}
    )


def test_probe_finds_a_planted_provenance_cue() -> None:
    out = provenance_probe(panel(leak=True), ["f", "g"], seed=0)
    assert out["auc"] > 0.95 and out["top_features"][0][0] == "f"


def test_probe_is_near_chance_without_a_cue() -> None:
    assert 0.4 < provenance_probe(panel(leak=False), ["f", "g"], seed=0)["auc"] < 0.6


def test_mules_are_excluded() -> None:
    p = panel(leak=True).assign(label=["mule"] * 1_000 + ["normal"] * 1_000)
    out = provenance_probe(p, ["f", "g"], seed=0)
    assert out["simulated_share"] == 0.5


def test_construction_probe_reads_planted_timing() -> None:
    rng = np.random.default_rng(0)
    n = 2_000
    mule = (np.arange(n) % 10 == 0).astype(int)
    p = pd.DataFrame(
        {
            "is_mule": mule,
            "group": [f"G{i}" for i in range(n)],
            "account_age_days": np.where(mule == 1, 20, 2_000) + rng.normal(0, 5, n),
            "days_to_first_credit": rng.normal(size=n),
            "days_to_first_big_credit": rng.normal(size=n),
        }
    )
    assert construction_probe(p, seed=0)["auc"] > 0.95
