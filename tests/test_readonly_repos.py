"""Importing aml-pipeline through `_compat` writes no .pyc into its tree (ADR-048 D)."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_bridges_disable_bytecode_writes(tmp_path: Path) -> None:
    pytest.importorskip("src.data", reason="aml-pipeline not linked (scripts/link_old_repos.sh)")
    spec = importlib.util.find_spec("src")  # locate aml-pipeline without a `src` import here
    assert spec is not None and spec.submodule_search_locations
    pipeline_root = str(Path(next(iter(spec.submodule_search_locations))).resolve().parent)
    # With a cache prefix, Python would write every compiled module under tmp_path; stale
    # caches next to the sources are then ignored, so each `src` module really compiles.
    env = os.environ | {"PYTHONPYCACHEPREFIX": str(tmp_path)}
    code = ("import sys; import mule_sop._compat.pipeline, mule_sop._compat.ui; "
            "print(sys.dont_write_bytecode)")  # fmt: skip
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                         text=True, check=True, cwd=ROOT)  # fmt: skip
    assert out.stdout.strip().endswith("True")
    written = [p for p in tmp_path.rglob("*.pyc") if pipeline_root.lstrip("/") in str(p)]
    assert written == []  # nothing compiled from aml-pipeline was written
