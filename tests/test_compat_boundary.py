"""Import rules from ADR-001 / ADR-004, checked on the source text."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGES = {  # the only aml-pipeline importers: pipeline code, and the app's UI widgets (ADR-047)
    ROOT / "src/mule_sop/_compat/pipeline.py",
    ROOT / "src/mule_sop/_compat/ui.py",
}
PIPELINE_IMPORT = re.compile(r"^\s*(from|import)\s+src(\.|\s|$)", re.MULTILINE)


def python_files() -> list[Path]:
    return [p for d in ("src", "tests", "scripts") for p in (ROOT / d).rglob("*.py")]


def test_only_bridge_imports_pipeline() -> None:
    files = [p for p in python_files() if p not in BRIDGES]
    offenders = [p for p in files if PIPELINE_IMPORT.search(p.read_text())]
    assert offenders == []


def test_openai_client_never_used() -> None:
    client = re.compile(r"^\s*(from|import)\s+[\w.]*llm_client", re.MULTILINE)
    offenders = [p for p in python_files() if client.search(p.read_text())]
    assert offenders == []


def test_bridge_imports_when_linked() -> None:
    pytest.importorskip("src.data", reason="aml-pipeline not linked (scripts/link_old_repos.sh)")
    from mule_sop._compat import pipeline

    assert callable(pipeline.ollama_chat)
    assert pipeline.second_opinion_text(None, 1) == "GNN second opinion: not available"
