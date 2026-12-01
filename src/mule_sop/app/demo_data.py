"""Slim demo bundle committed to the repo (`demo_data/`, v1.0.1).

Build: `python -m mule_sop.app.demo_data`.

The app reads `outputs/` when a full bundle is there, else this folder, so a fresh clone (or a
hosted copy) runs all pages and the 9 demo steps without the simulator, Ollama or Drive.

Built from `outputs/` only:
- `app/`: a subset of the cases (every case with a pre-generated draft, the demo picks and up
  to `PER_GROUP` cases of each state/flow/group), the requests and grievances they use, meta,
  and a fresh audit chain of their events (every file at most 1 MB);
- `str/`: referral package and STR draft for each pre-generated case (no checkpoints, no raw
  model output);
- the evidence reports the Evidence page cites.

Every label-revealing simulator account id (mule, layer, beneficiary...) is replaced by its
neutral display id before writing, so the committed files hold no raw ids (`no_raw_ids`).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from mule_sop.app.data import EVIDENCE, MASKED, Display
from mule_sop.config import Settings
from mule_sop.workflow.audit import AuditStore

ROOT = Path(__file__).resolve().parents[3]
DEMO_DATA = ROOT / "demo_data"
MAX_BYTES = 5_000_000  # the whole folder (owner rule)
MAX_FILE_BYTES = 1_000_000  # each file (owner rule; pre-commit check-added-large-files)
AUDIT_NAME = "audit.sqlite"
PER_GROUP = 8  # cases kept per (state, flow, group), besides drafted and demo cases


def no_raw_ids(text: str) -> bool:
    return MASKED.search(text) is None


def _masked(value: Any, display: Display) -> Any:
    """`value` with every raw account id replaced (round trip through JSON text)."""
    return json.loads(display.text(json.dumps(value, default=str)))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, separators=(",", ":"), default=str))


def _audit(src: Path, dest: Path, display: Display, case_ids: set[str]) -> int:
    """Re-append the kept cases' events, masked, in the same order: a valid chain."""
    if dest.exists():
        dest.unlink()
    store = AuditStore(dest)
    rows = [r for r in sqlite3.connect(src).execute(
        "SELECT case_id, ts, actor, action, payload, retain_until FROM events ORDER BY seq"
    ).fetchall() if r[0] in case_ids]  # fmt: skip
    for case_id, ts, actor, action, payload, retain in rows:
        store.append(case_id, datetime.fromisoformat(ts), display.text(actor), action,
                     _masked(json.loads(payload), display),
                     datetime.fromisoformat(retain) if retain else None)  # fmt: skip
    store.db.execute("VACUUM")
    store.db.close()
    return len(rows)


def pick_cases(cases: list[dict[str, Any]], must: set[str]) -> list[dict[str, Any]]:
    """Drafted and demo cases, plus the first PER_GROUP of each (state, flow, group)."""
    seen: dict[tuple[str, str, str], int] = {}
    kept = []
    for c in sorted(cases, key=lambda c: c["case_id"]):
        key = (c["state"], c["flow"], c["group"])
        seen[key] = seen.get(key, 0) + 1
        if c["case_id"] in must or seen[key] <= PER_GROUP:
            kept.append(c)
    return kept


def build(source: Path, dest: Path = DEMO_DATA) -> dict[str, int]:
    app = source / "app"
    meta = json.loads((app / "meta.json").read_text())
    audit_src = app / Path(meta["audit_path"]).name
    display = Display(meta.get("display_ids", {}))
    drafted = {
        p.stem for p in (source / "str" / "checkpoints").glob("CASE*.json")
        if (source / "str" / f"{p.stem}_referral.md").exists()
    }  # fmt: skip
    cases = pick_cases(json.loads((app / "cases.json").read_text()),
                       drafted | {meta["demo"]["case_id"]})  # fmt: skip
    ids = {c["case_id"] for c in cases}
    used = {s["request_id"] for c in cases for s in c["sources"] if s.get("request_id")}
    used.add(meta["demo"]["late_request_id"])
    requests = [r for r in json.loads((app / "requests.json").read_text())
                if r["request_id"] in used]  # fmt: skip
    grievances = [g for g in json.loads((app / "grievances.json").read_text())
                  if g["case_id"] in ids]  # fmt: skip
    for old in [*(dest / "app").glob("*"), *(dest / "str").glob("CASE*")]:
        old.unlink()  # only files this builder writes
    subset = {"cases": len(cases), "of_cases": len(json.loads((app / "cases.json").read_text()))}
    meta = _masked(meta, display) | {"display_ids": {}, "audit_path": AUDIT_NAME,
                                     "subset": subset}  # fmt: skip
    for name, value in (("cases.json", cases), ("requests.json", requests),
                        ("grievances.json", grievances)):  # fmt: skip
        _write_json(dest / "app" / name, _masked(value, display))
    _write_json(dest / "app" / "meta.json", meta)
    events = _audit(audit_src, dest / "app" / AUDIT_NAME, display, ids)
    for cid in sorted(drafted):
        saved = json.loads((source / "str" / "checkpoints" / f"{cid}.json").read_text())
        draft = {k: v for k, v in saved["draft"].items() if k != "raw"}  # raw model text: not shown
        _write_json(dest / "str" / f"{cid}_referral.json", _masked(saved["package"], display))
        _write_json(dest / "str" / f"{cid}_str_draft.json",
                    _masked({"draft": draft, "time_to_ready": saved.get("time_to_ready")},
                            display))  # fmt: skip
        referral = (source / "str" / f"{cid}_referral.md").read_text()
        (dest / "str" / f"{cid}_referral.md").write_text(display.text(referral))
    for relative in sorted({rel for _, _, rel, _, _ in EVIDENCE}):
        (dest / relative).parent.mkdir(parents=True, exist_ok=True)
        (dest / relative).write_text(display.text((source / relative).read_text()))
    files = [p for p in dest.rglob("*") if p.is_file()]
    too_big = [p.name for p in files if p.stat().st_size > MAX_FILE_BYTES]
    size = sum(p.stat().st_size for p in files)
    if too_big or size > MAX_BYTES:
        raise ValueError(f"demo_data is {size:,} bytes; files over 1 MB: {too_big}")
    return {"cases": len(cases), "requests": len(requests), "events": events,
            "drafts": len(drafted), "bytes": size}  # fmt: skip


def main() -> None:
    result = build(Path(Settings().output_dir))
    print(f"demo_data/: {result['cases']} cases, {result['requests']} requests, "
          f"{result['drafts']} drafts, {result['events']} audit events, "
          f"{result['bytes'] / 1e6:.1f} MB")  # fmt: skip


if __name__ == "__main__":
    main()
