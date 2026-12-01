"""Smoke tests for top-level run functions (ADR-048 E): the heavy step (world simulation,
seed runs) is replaced by a small fake; everything around it (config, orchestration, claim
computation, report and file writing) runs for real."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(ROOT)  # configs/ are relative to the repo root
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    return tmp_path


def test_sensitivity_main_writes_report_with_claims(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mule_sop import sensitivity

    keys = [k for k, _, _ in sensitivity.METRICS + sensitivity.EXTRA]
    calls: list[int] = []

    def fake_level(
        settings: Any, seed: int, sim_tree: Any, wf: Any, folder: Path
    ) -> dict[str, float]:
        calls.append(seed)
        return {k: 1.0 for k in keys} | {"capture": 0.8, "genuine_release_days": 7.0}

    cfg = out / "sensitivity.yaml"
    real = (ROOT / "configs" / "sensitivity.yaml").read_text()
    cfg.write_text(real.replace("seeds: [42, 43, 44, 45, 46]", "seeds: [42]"))
    monkeypatch.setattr(sensitivity, "CONFIG", cfg)
    monkeypatch.setattr(sensitivity, "run_level", fake_level)
    sensitivity.main()
    report = (out / "sensitivity" / "report.md").read_text()
    assert "## Claims we can make" in report and "request_delay_hours" in report
    assert len(calls) == 1 + 2 * 4  # base + two levels for each of four assumptions
    assert json.loads((out / "sensitivity" / "metrics.json").read_text())["runs"] == len(calls)


def fake_runs(
    arms: dict[str, str], seeds: list[int]
) -> tuple[list[Any], dict[str, Any], pd.DataFrame]:
    budgets = ["0.001", "0.005", "0.01"]
    per_seed = {str(s): {"mules": 2.0} | {a: {b: {"recall": 0.5, "precision": 0.1} for b in budgets}
                                          for a in arms} for s in seeds}  # fmt: skip
    rows = [{"account_id": f"M{s}-{i}", "seed": s} | {a: (i + j) % 2 == 0
             for j, a in enumerate(arms)} for s in seeds for i in range(2)]  # fmt: skip
    units = pd.DataFrame(rows)
    return [pd.Timestamp("2022-09-10")], per_seed, units


@pytest.mark.parametrize("which", ["powered", "confirm"])
def test_gnn_eval_mains_write_reports(
    which: str, out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mule_sop.detection import gnn_eval

    def fake(seeds: list[int], arms: dict[str, str], budget: float, weight: float) -> Any:
        return fake_runs(arms, seeds)

    monkeypatch.setattr(gnn_eval, "run_seeds", fake)
    (gnn_eval.powered_main if which == "powered" else gnn_eval.confirm_main)()
    folder = out / "detection"
    result = json.loads((folder / f"gnn_{which}.json").read_text())
    assert (folder / f"gnn_{which}.md").read_text().startswith("#")
    assert (folder / f"gnn_{which}_units.csv").exists()
    gains = result["gain"] if which == "powered" else {"c": result["gain"]}
    assert all({"gain", "lo", "hi"} <= set(g) for g in gains.values())


def test_prepare_main_writes_the_bundle(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from mule_sop.app import prepare

    requests = pd.DataFrame([{"request_id": "REQ1", "txn_id": "T1", "reported_amount": "100.0",
                              "txn_ts": "2022-09-02T10:00:00",
                              "received_ts": "2022-09-03T10:00:00"}])  # fmt: skip
    world = SimpleNamespace(
        labels=pd.DataFrame({"account_id": ["M1"], "label": ["mule"]}),
        accounts=pd.DataFrame({"account_id": ["M1"], "open_date": [pd.Timestamp("2022-08-01")]}),
        police_requests=requests,
    )
    sim = SimpleNamespace(
        run=lambda: None,
        engine=SimpleNamespace(cases={}),
        ledger=None,
        grievances=SimpleNamespace(items={}),
    )
    cfg = {"start": "2022-09-01", "horizon_days": 90}
    monkeypatch.setattr(prepare, "build_simulation", lambda *a, **k: (sim, world, cfg, 1, 0))
    monkeypatch.setattr(prepare, "metrics", lambda s, end: {"cases": 0, "nested": {"x": 1}})
    view = {"until": "2022-09-03T10:00:00", "victim_edge": {}, "ours": [], "ours_edges": [],
            "naive": [], "naive_edges": []}  # fmt: skip
    monkeypatch.setattr(prepare, "trace_request", lambda *a, **k: view)
    prepare.main()
    folder = out / "app"
    meta = json.loads((folder / "meta.json").read_text())
    assert meta["summary"] == {"cases": 0}  # nested metrics left out
    assert {"case_id", "late_request_id", "late_days"} <= set(meta["demo"])
    assert json.loads((folder / "requests.json").read_text())[0]["request_id"] == "REQ1"
    assert json.loads((folder / "cases.json").read_text()) == []
