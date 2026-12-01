"""Loaders for the offline demo app (ADR-047): no Streamlit import, so they are unit-tested.

The app reads only the precomputed bundle (`python -m mule_sop.app.prepare`) and saved
report files under the output directory. Evidence is rendered verbatim from those files,
never typed by hand.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BANNER = "Prototype · synthetic data only"
EXTERNAL_SCORE = "External score (simulated — stands in for MuleHunter or similar)"
DEMO_PHONE = "+91 00000 00000 (demo number)"  # replaces the bank config's phone placeholder
MASKED = re.compile(r"\bSIM-(?!VIC|SHOP|REQ|TXN)[A-Z]+\d+\b")  # shown as ACC-nnnn
CITATION = re.compile(r"\[(F\d+)\]")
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
class Display:
    """Display-only neutral account ids (ADR-047): mule/beneficiary/layer ids would reveal
    the simulation's labels. Victims (VIC) and shops (SHOP) keep their ids."""

    ids: dict[str, str] = field(default_factory=dict)

    def acc(self, account_id: str) -> str:
        if not MASKED.fullmatch(account_id):
            return account_id
        if account_id in self.ids:
            return self.ids[account_id]
        return "ACC-x" + hashlib.sha1(account_id.encode()).hexdigest()[:4]  # not in the bundle

    def text(self, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return MASKED.sub(lambda m: self.acc(m.group(0)), value)


@dataclass
class Bundle:
    cases: list[dict[str, Any]]
    requests: list[dict[str, Any]]
    meta: dict[str, Any]

    @property
    def display(self) -> Display:
        return Display(self.meta.get("display_ids", {}))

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


def late_headline(ours: dict[str, float], naive: dict[str, float], days: int) -> str:
    """Demo 9's one-sentence contrast, generated from the totals."""
    from mule_sop.tracing.hold import inr

    n_inn, o_inn = int(naive["innocent_accounts"]), int(ours["innocent_accounts"])
    naive_part = (
        f"{days} days after the victim paid, naive tracing freezes "
        f"{inr(naive['innocent_inr'])} on {n_inn} innocent account{'s' * (n_inn != 1)} "
        "with no review step"
    )
    if o_inn == 0:
        ours_part = f"ours holds {inr(ours['total_inr'])} and no innocent account"
    else:
        sent = int(ours["innocent_flagged"])
        who = f"all {o_inn}" if sent == o_inn else f"{sent} of {o_inn}"
        ours_part = (
            f"ours proposes {inr(ours['total_inr'])} on {int(ours['accounts'])} accounts and "
            f"sends {who} innocent account{'s' * (o_inn != 1)} to review before any hold"
        )
    return f"{naive_part}; {ours_part}."


def fact_texts(facts_section: list[str]) -> dict[str, str]:
    """F-id -> the fact's text, from the draft's template facts section."""
    out = {}
    for fact in facts_section:
        ids = CITATION.findall(fact)
        if ids:
            out[ids[-1]] = CITATION.sub("", fact).strip()
    return out


def cite_html(sentence: str, facts: dict[str, str]) -> str:
    """The sentence as HTML with each [Fnn] citation showing its fact on hover."""

    def tag(fid: str) -> str:
        fact = html.escape(facts.get(fid, "fact not found"), quote=True)
        return (f'<span title="{fact}" style="text-decoration:underline dotted;cursor:help;">'
                f"[{fid}]</span>")  # fmt: skip

    parts = CITATION.split(sentence)  # text, id, text, id, ...
    out = [tag(part) if i % 2 else html.escape(part) for i, part in enumerate(parts)]
    return "".join(out)
