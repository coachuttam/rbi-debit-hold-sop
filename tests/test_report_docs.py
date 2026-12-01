"""Report docs are generated from saved outputs only, with citations (Step 12)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from mule_sop.report_docs import Src

ROOT = Path(__file__).resolve().parents[1]
REPORT = "# R\n\n## Table\n\n| | a | b |\n|---|---|---|\n| recall | 1.5% | 2.5% |\n\n## Next\n"


def test_rows_and_headers_are_read_verbatim_and_cited(tmp_path: Path) -> None:
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "report.md").write_text(REPORT)
    s = Src(tmp_path)
    assert s.header("x/report.md", "Table") == ["a", "b"]
    assert s.row("x/report.md", "Table", "recall") == ["1.5%", "2.5%"]
    with pytest.raises(KeyError):
        s.row("x/report.md", "Table", "precision")
    assert s.cite("x/report.md", "Table") == "`outputs/x/report.md` § Table"


MAX_BYTES = 1_000_000  # each tracked evidence file stays small (owner rule)


def tracked(path: str) -> bool:
    import subprocess

    out = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=ROOT,
                         capture_output=True, text=True)  # fmt: skip
    return out.returncode == 0


def test_generated_docs_match_tracked_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runs on a fresh clone: the cited outputs are tracked (allowlist in .gitignore)."""
    from mule_sop import report_docs

    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("OUTPUT_DIR", str(ROOT / "outputs"))
    monkeypatch.setattr(report_docs, "DOCS", tmp_path)
    s = report_docs.Src(ROOT / "outputs")
    report_docs.numbers(s)  # records every file a number is read from
    report_docs.main()
    cited: set[str] = set()
    for name in ("REPORT.md", "MODEL_CARD.md", "CLAIMS.md"):
        text = (tmp_path / name).read_text()
        cited |= set(re.findall(r"`outputs/([^`]+)`", text))
        assert (
            text == (ROOT / "docs" / name).read_text()
        ), f"docs/{name} is stale: rerun report_docs"
    for f in sorted(cited | s.read):
        path = ROOT / "outputs" / f
        assert tracked(
            f"outputs/{f}"
        ), f"outputs/{f} is not tracked (add it to the .gitignore allowlist)"
        assert path.stat().st_size <= MAX_BYTES, f"outputs/{f} is over 1 MB"
        assert "/Users/" not in path.read_text(), f"outputs/{f} holds a local path"


def test_readme_results_table_matches_the_generated_claims() -> None:
    """The README results table is copied from docs/CLAIMS.md and must not drift."""
    claims = (ROOT / "docs" / "CLAIMS.md").read_text()
    rows = [ln for ln in claims.split("## Retired")[0].splitlines() if ln.startswith("| ")]
    readme = (ROOT / "README.md").read_text()
    assert len(rows) > 5
    assert all(r in readme for r in rows), [r for r in rows if r not in readme]
