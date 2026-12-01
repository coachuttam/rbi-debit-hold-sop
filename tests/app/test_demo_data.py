"""The committed demo bundle (demo_data/, v1.0.1): small, no raw ids, enough for every page and
the 9 demo steps on a fresh clone; the app falls back to it; live drafting needs Ollama."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from mule_sop.app.data import (
    EVIDENCE,
    load_bundle,
    ollama_reachable,
    resolve_output_dir,
    str_cases,
    str_files,
)
from mule_sop.app.demo_data import DEMO_DATA, MAX_BYTES, MAX_FILE_BYTES, no_raw_ids
from mule_sop.workflow.audit import AuditStore

ROOT = Path(__file__).resolve().parents[2]


def tracked(path: Path) -> bool:
    out = subprocess.run(["git", "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                         cwd=ROOT, capture_output=True)  # fmt: skip
    return out.returncode == 0


def test_demo_data_is_small_tracked_and_has_no_raw_ids() -> None:
    files = [p for p in DEMO_DATA.rglob("*") if p.is_file()]
    assert sum(p.stat().st_size for p in files) <= MAX_BYTES
    assert all(p.stat().st_size <= MAX_FILE_BYTES for p in files)
    assert all(tracked(p) for p in files), [p for p in files if not tracked(p)]
    for p in files:
        if p.suffix != ".sqlite":
            text = p.read_text()
            assert no_raw_ids(text), p
            assert "/Users/" not in text, p
    store = AuditStore(DEMO_DATA / "app" / "audit.sqlite")
    assert store.verify()  # a valid chain over the masked events
    assert no_raw_ids(json.dumps(store.events()))


def test_demo_data_holds_what_the_pages_and_demo_steps_read() -> None:
    b = load_bundle(DEMO_DATA)
    assert b.meta["display_ids"] == {}  # ids are already neutral
    assert b.meta["subset"]["cases"] == len(b.cases) < b.meta["subset"]["of_cases"]
    used = {s["request_id"] for c in b.cases for s in c["sources"] if s.get("request_id")}
    assert used <= {r["request_id"] for r in b.requests}  # every case's request is there
    assert {g["case_id"] for g in b.grievances} <= {c["case_id"] for c in b.cases}
    demo = b.meta["demo"]
    c = b.case(demo["case_id"])
    assert b.request(demo["late_request_id"])
    assert any(s.get("kind") == "police" for s in c["sources"])
    ids = str_cases(DEMO_DATA)
    assert len(ids) == 20 and demo["case_id"] in ids  # step 8 has its draft
    assert not (DEMO_DATA / "str" / "checkpoints").exists()
    files = str_files(DEMO_DATA, demo["case_id"])
    assert files is not None and files["draft"]["checks"] and "raw" not in files["draft"]
    for _, _, relative, _, _ in EVIDENCE:
        assert (DEMO_DATA / relative).is_file(), relative


@pytest.mark.skipif(not (ROOT / "outputs" / "app" / "meta.json").exists(),
                    reason="needs the full bundle in outputs/")  # fmt: skip
def test_demo_data_is_rebuilt_from_the_current_outputs(tmp_path: Path) -> None:
    from mule_sop.app.demo_data import build

    build(ROOT / "outputs", tmp_path)
    for p in tmp_path.rglob("*"):
        if p.is_file() and p.suffix != ".sqlite":
            rel = p.relative_to(tmp_path)
            assert p.read_text() == (DEMO_DATA / rel).read_text(), f"rebuild demo_data: {rel}"


def test_app_falls_back_to_demo_data(tmp_path: Path) -> None:
    assert resolve_output_dir(tmp_path, DEMO_DATA) == DEMO_DATA  # nothing in outputs/
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "meta.json").write_text("{}")  # a fresh clone tracks only this file
    assert resolve_output_dir(tmp_path, DEMO_DATA) == DEMO_DATA
    for name in ("cases.json", "requests.json"):
        (tmp_path / "app" / name).write_text("[]")
    assert resolve_output_dir(tmp_path, DEMO_DATA) == tmp_path


def test_app_finds_demo_data_from_the_repo_root_not_its_install_path() -> None:
    from mule_sop.app import views

    assert not views.DEMO_DATA.is_absolute()  # site-packages installs must still find it
    assert (ROOT / views.DEMO_DATA / "app" / "meta.json").exists()


def test_ollama_reachable_only_when_it_answers() -> None:
    class Tags(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200 if self.path == "/api/tags" else 404)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Tags)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert ollama_reachable(f"127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    assert not ollama_reachable(f"http://127.0.0.1:{server.server_port}", timeout=0.2)


def reports_only() -> None:
    from mule_sop.app import views

    views.reports_page()


def test_generate_live_is_hidden_without_ollama(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from streamlit.testing.v1 import AppTest

    from mule_sop.app import views

    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))  # empty: the app uses demo_data/
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")  # nothing listens there
    views.bundle.clear()
    views.ollama_up.clear()
    at = AppTest.from_function(reports_only, default_timeout=30).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not any("Generate live" in e.label for e in at.expander)
    assert any("Live drafting is off" in c.value for c in at.caption)
    views.ollama_up.clear()


def test_server_address_is_local_unless_overridden_at_launch() -> None:
    def address(env: dict[str, str]) -> str:
        out = subprocess.run([sys.executable, "-m", "streamlit", "config", "show"], cwd=ROOT,
                             env=os.environ | env, capture_output=True, text=True)  # fmt: skip
        return next(ln for ln in out.stdout.splitlines() if ln.startswith("address ="))

    assert address({}) == 'address = "localhost"'
    assert address({"STREAMLIT_SERVER_ADDRESS": "0.0.0.0"}) == 'address = "0.0.0.0"'
