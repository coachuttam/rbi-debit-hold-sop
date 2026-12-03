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

BANNER = "Prototype · synthetic data only · dates from the synthetic dataset"
# The external-score slot (fusion.components.external) is not connected: no score is supplied,
# so the app never shows any number there (the fused score is the "detection score").
EXTERNAL_SCORE = "External score"
NOT_CONNECTED = "— not connected"
EXTERNAL_SLOT = "slot for MuleHunter or similar; no score supplied, so results contain none"
DEMO_PHONE = "+91 00000 00000 (demo number)"  # replaces the bank config's phone placeholder
MASKED = re.compile(r"\bSIM-(?!VIC|SHOP|REQ|TXN)[A-Z]+\d+\b")  # shown as ACC-nnnn
CITATION = re.compile(r"\[(F\d+)\]")
SHOP = re.compile(r"SIM-SHOP(\d+)")
AMOUNT = re.compile(r"\bamount (\d+(?:\.\d+)?)\b")
TRAILING_CITES = re.compile(r"\s*([.!?])((?:\s*\[F\d+(?:,\s*F\d+)*\])+)\s*$")
CITATIONS = re.compile(r"\[(F\d+(?:,\s*F\d+)*)\]")  # [F05] or [F05, F04]
REFERRAL_STATE = re.compile(r"state: [A-Z_]+; generated (\S+)")
LIVE_LLM_WARNING = (
    "Generating live loads the local fine-tuned model through Ollama (about 5 GB of RAM). "
    "On an 8 GB laptop close other apps first; generation takes a few minutes."
)

# Evidence page: (group, title, report file under the output dir, section heading prefix,
# unit for bracketed level ranges). Groups render in this order; the first is shown open.
CLAIMS_GROUP, WORKED_GROUP, FAILED_GROUP = (
    "Claims we can make",
    "What the evidence shows",
    "What didn't work",
)
EVIDENCE: list[tuple[str, str, str, str, str]] = [
    (CLAIMS_GROUP, "Claims we can make", "sensitivity/report.md", "Claims we can make", "h"),
    (WORKED_GROUP, "Capture vs police request delay", "sensitivity/report.md",
     "request_delay_hours", "h"),
    (WORKED_GROUP, "Sensitivity: victims per mule", "sensitivity/report.md",
     "victims_per_mule", "victims"),
    (WORKED_GROUP, "Sensitivity: genuine customers' reply rates", "sensitivity/report.md",
     "reply_rates_genuine", ""),
    (WORKED_GROUP, "Sensitivity: police continue-order rate", "sensitivity/report.md",
     "police_continue_share", ""),
    (WORKED_GROUP, "Tracing defaults re-checked on fresh seeds: pass rule",
     "tracing/fresh_seeds/report.md", "Re-validation on fresh seeds", ""),
    (WORKED_GROUP, "Tracing rules vs naive tracing", "tracing/fresh_seeds/report.md",
     "Rules vs naive baseline", ""),
    (WORKED_GROUP, "Tracing vs request delay", "tracing/fresh_seeds/report.md",
     "Request delay after the victim credit", ""),
    (FAILED_GROUP, "GNN: confirmatory test on fresh seeds (no measurable gain)",
     "detection/gnn_confirm.md", "Pre-registered claim", ""),
    (FAILED_GROUP, "GNN: confirmatory test, recall by budget", "detection/gnn_confirm.md",
     "Recall", ""),
    (FAILED_GROUP, "GNN: powered evaluation (gain came from fusion, not the GNN)",
     "detection/gnn_powered.md", "Pre-registered claim", ""),
]  # fmt: skip
NAMES = {  # display names for arm, rule and metric keys in the saved reports (formatting only)
    "c_fused_rank_gnn": "Fused + GNN rank average", "a_fused_gnn": "Fused + GNN (weighted)",
    "b_rank_average": "Behaviour + GNN rank average", "fused_no_gnn": "Fused, no GNN",
    "naive_baseline": "Naive tracing", "lowest_intermediate_balance": "Lowest intermediate balance",
    "innocent_accounts_held": "innocent accounts held", "innocent_inr_held": "innocent ₹ held",
    "behaviour": "Behaviour only", "proportional": "Proportional", "fifo": "FIFO",
    "lifo": "LIFO", "main:": "per complaint:", "merged:": "merged per account:",
}  # fmt: skip
SHARES = re.compile(r'\{"genuine": ([\d.]+), "partial": ([\d.]+), "none": ([\d.]+)\}')
RANGE = re.compile(r"\[(\d+), (\d+)\]")
SEED_LIST = re.compile(r"\[(\d+(?:, \d+){2,})\]")
RAW_INR = re.compile(r"(innocent ₹ held default )([\d,.]+)( vs naive )([\d,.]+)")
SEEDS = re.compile(r"[Ss]eeds (?:\[([\d, ]+)\]|(\d+)-(\d+))")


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

    def short(self, account_id: str) -> str:
        """Graph labels: shops as SHOP-nnnn (display only); others as `acc`."""
        m = SHOP.fullmatch(account_id)
        return f"SHOP-{int(m.group(1)):04d}" if m else self.acc(account_id)

    def text(self, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return MASKED.sub(lambda m: self.acc(m.group(0)), value)


@dataclass
class Bundle:
    cases: list[dict[str, Any]]
    requests: list[dict[str, Any]]
    meta: dict[str, Any]
    grievances: list[dict[str, Any]] = field(default_factory=list)

    @property
    def display(self) -> Display:
        return Display(self.meta.get("display_ids", {}))

    def case(self, case_id: str) -> dict[str, Any]:
        return next(c for c in self.cases if c["case_id"] == case_id)

    def request(self, request_id: str) -> dict[str, Any]:
        return next(r for r in self.requests if r["request_id"] == request_id)


BUNDLE_FILES = ("cases.json", "requests.json", "meta.json")


def load_bundle(output_dir: Path) -> Bundle:
    folder = output_dir / "app"
    names = BUNDLE_FILES
    missing = [n for n in names if not (folder / n).exists()]
    if missing:
        raise BundleMissing(
            f"Demo bundle missing in {folder} ({', '.join(missing)}). "
            "Run `python -m mule_sop.app.prepare` once (about 1 minute)."
        )
    cases, requests, meta = (json.loads((folder / n).read_text()) for n in names)
    path = folder / "grievances.json"  # absent in bundles built before ADR-049
    grievances = json.loads(path.read_text()) if path.exists() else []
    return Bundle(cases, requests, meta, grievances)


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


def seed_set(text: str) -> str:
    """The report's seed set as written in it, e.g. 'seeds 42–46'."""
    m = SEEDS.search(text)
    if not m:
        return "seeds not stated"
    if m.group(1):
        seeds = [int(s) for s in m.group(1).split(",")]
        consecutive = seeds == list(range(seeds[0], seeds[-1] + 1))
        return (
            f"seeds {seeds[0]}–{seeds[-1]}"
            if consecutive
            else f"seeds {', '.join(map(str, seeds))}"
        )
    return f"seeds {m.group(2)}–{m.group(3)}"


def _span(numbers: str) -> str:
    n = [int(s) for s in numbers.split(",")]
    return f"{n[0]}–{n[-1]}" if n == list(range(n[0], n[-1] + 1)) else ", ".join(map(str, n))


def pretty(text: str, unit: str = "") -> str:
    """Display formatting of a saved report section; the numbers themselves are unchanged."""
    from mule_sop.tracing.hold import inr

    text = SHARES.sub(lambda m: " · ".join(f"{k} {float(v):.0%}" for k, v in
                                           zip(("genuine", "partial", "none"), m.groups(),
                                               strict=True)), text)  # fmt: skip
    text = SEED_LIST.sub(lambda m: _span(m.group(1)), text)
    text = RANGE.sub(lambda m: f"{m.group(1)}–{m.group(2)}{' ' + unit if unit else ''}", text)
    for raw, name in sorted(NAMES.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"(?<![\w-]){re.escape(raw)}(?![\w-])", name, text)
    return RAW_INR.sub(lambda m: f"{m.group(1)}{inr(float(m.group(2).replace(',', '')))}"
                       f"{m.group(3)}{inr(float(m.group(4).replace(',', '')))}", text)  # fmt: skip


def evidence(output_dir: Path) -> list[dict[str, Any]]:
    """Every evidence block: group, title with the report's seed set, source file, its
    verbatim section formatted for display (or why it's missing)."""
    out = []
    for group, title, relative, heading, unit in EVIDENCE:
        path = output_dir / relative
        text = path.read_text() if path.exists() else ""
        body = section(text, heading) if text else None
        if body is not None:
            body = pretty(body.split("\n", 1)[1].strip() if "\n" in body else "", unit)
        why = None if body else f"section '{heading}' not found in {relative}"
        out.append({"group": group, "title": f"{title} ({seed_set(text)})", "file": relative,
                    "heading": heading, "body": body, "missing": why})  # fmt: skip
    return out


def str_files(output_dir: Path, case_id: str) -> dict[str, Any] | None:
    """Pre-generated referral package and hybrid STR draft (Step 7) for a case, if any.

    Read from the drafting checkpoint (`outputs/str/checkpoints/`) or, in the committed demo
    bundle, from `<case>_referral.json` + `<case>_str_draft.json` (no checkpoints there)."""
    folder = output_dir / "str"
    ckpt = folder / "checkpoints" / f"{case_id}.json"
    referral = folder / f"{case_id}_referral.md"
    package, draft = folder / f"{case_id}_referral.json", folder / f"{case_id}_str_draft.json"
    if not referral.exists():
        return None
    if ckpt.exists():
        saved = json.loads(ckpt.read_text())
    elif package.exists() and draft.exists():
        saved = json.loads(draft.read_text()) | {"package": json.loads(package.read_text())}
    else:
        return None
    return {
        "referral_md": referral.read_text(),
        "package": saved["package"],
        "draft": saved["draft"],
        "time_to_ready": saved.get("time_to_ready"),
    }


def str_cases(output_dir: Path) -> list[str]:
    folder = output_dir / "str"
    found = {p.stem for p in (folder / "checkpoints").glob("CASE*.json")}
    found |= {p.name.removesuffix("_str_draft.json") for p in folder.glob("CASE*_str_draft.json")}
    return sorted(found)


def resolve_output_dir(configured: Path, demo_data: Path) -> Path:
    """The full bundle in `configured` (outputs/) if it is complete, else the committed demo
    bundle. A fresh clone tracks only outputs/app/meta.json (cited evidence), not the bundle."""
    complete = all((configured / "app" / n).exists() for n in BUNDLE_FILES)
    return configured if complete else demo_data


def audit_file(output_dir: Path, meta: dict[str, Any]) -> Path:
    """The bundle's audit database, which sits next to its meta.json."""
    return output_dir / "app" / Path(str(meta["audit_path"])).name


def ollama_reachable(host: str, timeout: float = 0.5) -> bool:
    """True if a local Ollama answers on `host` (the live-draft button is hidden otherwise)."""
    import urllib.error
    import urllib.request

    base = host if "://" in host else f"http://{host}"
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/api/tags", timeout=timeout) as r:
            return bool(r.status == 200)
    except (urllib.error.URLError, OSError, ValueError):
        return False


def totals(holds: list[dict[str, Any]], review_step: bool = True) -> dict[str, float]:
    """Proposals split into held and sent to review (ours), or all held (naive: no review).

    A proposal flagged likely innocent goes to review before any hold, so it is not held.
    """
    flagged = [h for h in holds if review_step and h["likely_innocent"]]
    held = [h for h in holds if h not in flagged]
    innocent = [h for h in holds if h["innocent"]]
    return {
        "accounts": float(len(holds)),
        "accounts_held": float(len(held)),
        "innocent_accounts": float(len(innocent)),
        "innocent_flagged": float(sum(h in flagged for h in innocent)),
        "innocent_held": float(sum(h in held for h in innocent)),
        "innocent_inr": float(sum(h["amount"] for h in innocent)),
        "innocent_review_inr": float(sum(h["amount"] for h in innocent if h in flagged)),
        "innocent_held_inr": float(sum(h["amount"] for h in innocent if h in held)),
        "total_inr": float(sum(h["amount"] for h in holds)),
        "held_inr": float(sum(h["amount"] for h in held)),
        "review_inr": float(sum(h["amount"] for h in flagged)),
    }


def late_headline(ours: dict[str, float], naive: dict[str, float], days: int) -> str:
    """Demo 9's one-sentence contrast, generated from the totals (ours with its review step,
    naive without one)."""
    from mule_sop.tracing.hold import inr

    n_inn = int(naive["innocent_accounts"])
    naive_part = (
        f"{days} days after the victim paid, naive tracing freezes "
        f"{inr(naive['innocent_inr'])} on {n_inn} innocent account{'s' * (n_inn != 1)} "
        "with no review step"
    )
    sent, kept = int(ours["innocent_flagged"]), int(ours["innocent_held"])
    ours_part = f"ours holds {inr(ours['held_inr'])}"
    if sent:
        ours_part += (f" and sends {sent} innocent account{'s' * (sent != 1)} "
                      f"({inr(ours['innocent_review_inr'])}) to review instead of holding "
                      f"{'them' if sent != 1 else 'it'}")  # fmt: skip
    if kept:
        ours_part += (
            f"; {kept} innocent account{'s' * (kept != 1)} held ({inr(ours['innocent_held_inr'])})"
        )
    elif not sent:
        ours_part += " and no innocent account"
    return f"{naive_part}; {ours_part}."


def fact_texts(facts_section: list[str]) -> dict[str, str]:
    """F-id -> the fact's text, from the draft's template facts section."""
    out = {}
    for fact in facts_section:
        ids = CITATION.findall(fact)
        if ids:
            out[ids[-1]] = CITATION.sub("", fact).strip()
    return out


INERT = {"[": "&#91;", "]": "&#93;", "(": "&#40;", ")": "&#41;", "!": "&#33;", "*": "&#42;",
         "_": "&#95;", "`": "&#96;", "~": "&#126;", "#": "&#35;", "|": "&#124;"}  # fmt: skip


def inert(text: str) -> str:
    """LLM text for an HTML block: tags escaped and Markdown controls as entities, so no
    link, image or tag can render."""
    return "".join(INERT.get(ch, ch) for ch in html.escape(text, quote=True))


def cite_html(sentence: str, facts: dict[str, str]) -> str:
    """The sentence as HTML with each cited fact id ([F05] or [F05, F04]) showing its fact on
    hover."""

    def tag(fid: str) -> str:
        fact = html.escape(facts.get(fid, "fact not found"), quote=True)
        return (f'<span title="{fact}" style="text-decoration:underline dotted;cursor:help;">'
                f"{fid}</span>")  # fmt: skip

    parts = CITATIONS.split(sentence)  # text, ids, text, ids, ...
    out = [
        "[" + ", ".join(tag(f.strip()) for f in part.split(",")) + "]" if i % 2
        else inert(part)
        for i, part in enumerate(parts)
    ]  # fmt: skip
    return "".join(out)


def drafted_label(referral_md: str) -> str:
    """The referral package's state line as 'drafted at referral <date>' (display only)."""
    return REFERRAL_STATE.sub(lambda m: f"drafted at referral {_day(m.group(1))}", referral_md)


def _day(value: Any) -> str:
    import pandas as pd

    return str(pd.Timestamp(value).strftime("%d %b %Y"))


def deadline_event(case: dict[str, Any], key: str) -> tuple[str, str] | None:
    """(time, what happened) that answers a deadline, if anything did."""
    times, reason = case["times"], str(case.get("close_reason") or "")
    if key == "notice" and times.get("notice"):
        return times["notice"], "notice sent"
    if key == "explanation" and times.get("explanation"):
        return times["explanation"], "explanation received"
    if key == "decision" and times.get("explanation"):
        if times.get("referral") and times["referral"] >= times["explanation"]:
            return times["referral"], "decided: continue and refer"
        if times.get("closed"):
            return times["closed"], "decided: release"
    if key == "police_window" and times.get("closed") and reason.startswith("authority"):
        return times["closed"], "police direction"
    if key == "no_response_referral":
        if times.get("explanation"):
            return times["explanation"], "explanation received, no referral needed"
        if times.get("referral"):
            return times["referral"], "referred to the Jurisdictional Police Authority"
    return None


def deadline_basis(key: str, case: dict[str, Any], policy: Any) -> str:
    """Where each clock comes from: the RBI clause, or the bank's own policy."""
    t, n = policy.timers, policy.notice
    if key == "notice":
        if case.get("digital_contact", True):
            return f"bank policy ({n.digital_deadline_hours:g} h) — RBI says 'promptly' (68(3))"
        return "68(3): end of the next working day (no digital contact)"
    basis = {
        "explanation": f"68(3): {t.explanation_days} days from the hold",
        "no_response_referral": f"68(4): refer if no response {t.no_response_referral_days} "
                                "days after the notice",
        "decision": f"68(4): {t.decision_days} days from the explanation received",
        "police_window": f"68(8): day {t.police_window_days + 1} counted from the referral",
    }  # fmt: skip
    return basis.get(key, "")


def grievance_mis(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Complaints MIS (68(9)): filed, acknowledged on receipt, resolved in time, missed."""
    import statistics

    import pandas as pd

    days = [(pd.Timestamp(g["resolved"]) - pd.Timestamp(g["received"])).total_seconds() / 86_400
            for g in items if g.get("resolved")]  # fmt: skip
    return {
        "filed": len(items),
        "acknowledged_on_receipt": sum(g["acknowledged"] == g["received"] for g in items),
        "resolved": len(days),
        "resolved_in_time": sum(bool(g.get("resolved")) and not g["missed"] for g in items),
        "missed": sum(bool(g["missed"]) for g in items),
        "open": sum(not g.get("resolved") for g in items),
        "median_days_to_resolve": statistics.median(days) if days else None,
    }


def deadline_status(case: dict[str, Any], key: str, due: str, now: Any) -> str:
    """'met (<event> <date>)', 'missed', a countdown, or why the clock ended (ADR-047)."""
    import pandas as pd

    now = pd.Timestamp(now)
    if key in case["missed"]:
        return "missed"
    event = deadline_event(case, key)
    if event and pd.Timestamp(event[0]) <= now:
        return f"met ({event[1]} {_day(event[0])})"
    if pd.Timestamp(due) > now:
        left = pd.Timestamp(due) - now
        return f"due in {left.days} d {left.seconds // 3600} h"
    closed = case["times"].get("closed")
    if key == "explanation":
        return "lapsed: no explanation from the customer"
    if key == "police_window":
        return "ended: no police direction within the window"
    if closed and pd.Timestamp(closed) <= now:
        return f"not needed (case closed {_day(closed)})"
    return "lapsed"


def check_reason(problem: str) -> str:
    """A CHECK reason for display: amounts as ₹ (the text is otherwise unchanged)."""
    return AMOUNT.sub(lambda m: f"amount ₹{float(m.group(1)):,.2f}", problem)


def tidy_citations(sentence: str) -> str:
    """Citations after the sentence's final full stop move inside it, merged into one
    bracket: 'a mule [F03]. [F05]' -> 'a mule [F03, F05].' (display only)."""
    m = TRAILING_CITES.search(sentence)
    if not m:
        return sentence
    ids = re.findall(r"F\d+", m.group(2))
    head = sentence[: m.start()].rstrip()
    before = re.search(r"\[(F\d+(?:,\s*F\d+)*)\]$", head)
    if before:  # merge with a citation already at the end of the sentence
        ids = re.findall(r"F\d+", before.group(1)) + ids
        head = head[: before.start()].rstrip()
    return f"{head} [{', '.join(dict.fromkeys(ids))}]{m.group(1)}"


EXPLANATION_HEADING = "## Customer explanation"
BACKSLASHED = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|~])")


def split_referral(referral_md: str) -> tuple[str, str | None, str]:
    """(markdown before, the customer's explanation as plain text, markdown after).

    The customer's own words are untrusted: the app shows them as plain text, never as
    Markdown. Packages written before escaping (ADR-047 review) and after both work: any
    backslash escapes are undone first, so the plain text reads as the customer wrote it.
    """
    lines = referral_md.splitlines()
    start = next((i for i, x in enumerate(lines) if x.startswith(EXPLANATION_HEADING)), None)
    if start is None:
        return referral_md, None, ""
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
               len(lines))  # fmt: skip
    body = [x[2:] if x.startswith("> ") else x for x in lines[start + 1 : end] if x.strip()]
    text = html.unescape(BACKSLASHED.sub(r"\1", " ".join(body)))
    before = "\n".join(lines[: start + 1])
    return before, text, "\n".join(lines[end:])


def renders_as_markdown(relative: str) -> bool:
    """Only the evidence reports render as Markdown in the source viewer; any other file
    (referral packages, drafts, logs) is shown as plain text."""
    return relative in {file for _, _, file, _, _ in EVIDENCE}
