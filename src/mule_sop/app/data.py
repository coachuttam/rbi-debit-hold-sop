"""Loaders for the offline demo app (ADR-047): no Streamlit import, so they are unit-tested.

The app reads only the precomputed bundle (`python -m mule_sop.app.prepare`) and saved
report files under the output directory. Evidence is rendered verbatim from those files,
never typed by hand.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BANNER = "Prototype · synthetic data only"
EXTERNAL_SCORE = "External score (simulated — stands in for MuleHunter or similar)"
LIVE_LLM_WARNING = (
    "Generating live loads the local fine-tuned model through Ollama (about 5 GB of RAM). "
    "On an 8 GB laptop close other apps first; generation takes a few minutes."
)

# Evidence page: (title, report file relative to the output dir, section heading prefix).
EVIDENCE: list[tuple[str, str, str]] = [
    ("Claims we can make", "sensitivity/report.md", "Claims we can make"),
    ("Capture vs request delay", "sensitivity/report.md", "request_delay_hours"),
    ("Sensitivity: victims per mule", "sensitivity/report.md", "victims_per_mule"),
    ("Sensitivity: genuine reply rates", "sensitivity/report.md", "reply_rates_genuine"),
    ("Sensitivity: police continue-order rate", "sensitivity/report.md", "police_continue_share"),
    ("Tracing defaults on fresh seeds 100-109: pass rule", "tracing/fresh_seeds/report.md",
     "Re-validation on fresh seeds"),
    ("Tracing on fresh seeds: rules vs naive", "tracing/fresh_seeds/report.md",
     "Rules vs naive baseline"),
    ("Tracing on fresh seeds: request delay", "tracing/fresh_seeds/report.md",
     "Request delay after the victim credit"),
    ("GNN powered evaluation (seeds 44-66)", "detection/gnn_powered.md", "Pre-registered claim"),
    ("GNN confirmatory test, fresh seeds 67-89 (negative result)", "detection/gnn_confirm.md",
     "Pre-registered claim"),
    ("GNN confirmatory test: recall", "detection/gnn_confirm.md", "Recall"),
]  # fmt: skip


class BundleMissing(FileNotFoundError):
    """The demo bundle has not been prepared."""


@dataclass
class Bundle:
    cases: list[dict[str, Any]]
    requests: list[dict[str, Any]]
    meta: dict[str, Any]

    def case(self, case_id: str) -> dict[str, Any]:
        return next(c for c in self.cases if c["case_id"] == case_id)

    def request(self, request_id: str) -> dict[str, Any]:
        return next(r for r in self.requests if r["request_id"] == request_id)

    def cases_for_request(self, request_id: str) -> list[dict[str, Any]]:
        return [c for c in self.cases if any(x["source_id"] == request_id for x in c["lines"])]


def load_bundle(output_dir: Path) -> Bundle:
    folder = output_dir / "app"
    names = ("cases.json", "requests.json", "meta.json")
    missing = [n for n in names if not (folder / n).exists()]
    if missing:
        raise BundleMissing(
            f"Demo bundle missing in {folder} ({', '.join(missing)}). "
            "Run `python -m mule_sop.app.prepare` once (about 1 minute)."
        )
    cases, requests, meta = (json.loads((folder / n).read_text()) for n in names)
    return Bundle(cases, requests, meta)


def section(text: str, heading: str) -> str | None:
    """The markdown section (`## heading...`) up to the next `## `, heading included."""
    lines = text.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.startswith("## ")
         and line[3:].startswith(heading)), None,
    )  # fmt: skip
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).strip()


def safe_source(output_dir: Path, relative: str) -> Path:
    """A report file the app may show: only existing files under the output directory."""
    root = output_dir.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise PermissionError(f"not a report file under {output_dir}: {relative}")
    return path


def evidence(output_dir: Path) -> list[dict[str, Any]]:
    """Every evidence block: title, source file, its verbatim section (or why it's missing)."""
    out = []
    for title, relative, heading in EVIDENCE:
        path = output_dir / relative
        text = path.read_text() if path.exists() else ""
        body = section(text, heading) if text else None
        why = None if body else f"section '{heading}' not found in {relative}"
        out.append({"title": title, "file": relative, "heading": heading, "body": body,
                    "missing": why})  # fmt: skip
    return out


def str_files(output_dir: Path, case_id: str) -> dict[str, Any] | None:
    """Pre-generated referral package and hybrid STR draft (Step 7) for a case, if any."""
    folder = output_dir / "str"
    ckpt = folder / "checkpoints" / f"{case_id}.json"
    referral = folder / f"{case_id}_referral.md"
    if not ckpt.exists() or not referral.exists():
        return None
    saved = json.loads(ckpt.read_text())
    return {
        "referral_md": referral.read_text(),
        "draft_md": (folder / f"{case_id}_str_draft.md").read_text()
        if (folder / f"{case_id}_str_draft.md").exists()
        else "",
        "package": saved["package"],
        "draft": saved["draft"],
        "time_to_ready": saved.get("time_to_ready"),
    }


def str_cases(output_dir: Path) -> list[str]:
    return sorted(p.stem for p in (output_dir / "str" / "checkpoints").glob("CASE*.json"))


def totals(holds: list[dict[str, Any]]) -> dict[str, float]:
    """Accounts, innocent accounts (and flagged for review), innocent ₹ and total ₹ frozen."""
    innocent = [h for h in holds if h["innocent"]]
    return {
        "accounts": float(len(holds)),
        "innocent_accounts": float(len(innocent)),
        "innocent_flagged": float(sum(h["likely_innocent"] for h in innocent)),
        "innocent_inr": float(sum(h["amount"] for h in innocent)),
        "total_inr": float(sum(h["amount"] for h in holds)),
    }
