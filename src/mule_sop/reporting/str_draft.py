"""STR narrative draft (G) from a referral package, with fact citations (ADR-043).

- Facts are numbered (F01, F02, ...) from the package. Customer text is the only free
  text; it goes in an escaped <untrusted_customer_text> block and is treated as data.
- The local model (Ollama via `_compat.ollama_chat`, ADR-004) must end every sentence
  with fact ids, e.g. [F02, F05]. Each sentence is checked: at least one citation, only
  known ids, and every amount, date and account it writes must be in its cited facts.
  aml-pipeline's `fact_check.check_note` runs too, through an adapter (facts -> its
  evidence rows, sentences -> its note fields).
- If Ollama is unavailable the draft is built from templates (every sentence cited).
- The draft is labelled "format to be aligned with FIU-IND requirements"; no official
  field names are invented. The analyst edits and approves it.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from mule_sop.config import load_yaml
from mule_sop.reporting.referral import ReferralPackage

PROMPTS = Path(__file__).parent / "prompts"
CITATION = re.compile(r"\[(F\d{2}(?:\s*,\s*F\d{2})*)\]")
AMOUNT = re.compile(r"₹\s?(\d[\d,]*(?:\.\d{1,2})?)")
DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
SCORE = re.compile(r"(confidence|scored the account|score of|score)\s+\d+\.\d+", re.IGNORECASE)
ACCOUNT = re.compile(r"\bSIM-[A-Z]+\d+\b|\b\d{3,}/[0-9A-F]{6,}\b")
Chat = Callable[[list[dict[str, str]]], str]


class StrSettings(BaseModel):
    model: str
    prompt_version: str
    label: str
    max_facts: int
    num_ctx: int = 4096
    keep_alive: int = 0


def load_str_settings(path: Path = Path("configs/str.yaml")) -> StrSettings:
    """Model, prompt version and draft label."""
    return StrSettings.model_validate(load_yaml(path))


@dataclass
class Fact:
    fact_id: str
    text: str
    amounts: list[float] = field(default_factory=list)
    dates: list[str] = field(default_factory=list)
    accounts: list[str] = field(default_factory=list)
    untrusted: str | None = None  # customer's own words (data, never instructions)


@dataclass
class Draft:
    """Hybrid draft (ADR-043): template facts section + a short grounds-of-suspicion summary.

    The grounds come from the LLM (or from templates when it is unavailable). Every
    grounds sentence is checked; failing ones stay in the draft, highlighted for the
    analyst, never dropped.
    """

    label: str
    facts_section: list[str]
    grounds: list[str]
    source: str  # who wrote the grounds: "llm" or "template"
    model: str | None
    seconds: float
    checks: list[dict[str, Any]]  # one per grounds sentence
    check_note_violations: list[str]
    raw: str = ""

    @property
    def sentences(self) -> list[str]:
        return [*self.facts_section, *self.grounds]

    @property
    def cited_share(self) -> float:
        return float(sum(c["cited"] for c in self.checks)) / max(len(self.checks), 1)

    @property
    def flagged_share(self) -> float:
        return float(sum(bool(c["problems"]) for c in self.checks)) / max(len(self.checks), 1)

    @property
    def passes(self) -> bool:
        return all(not c["problems"] for c in self.checks) and not self.check_note_violations


def _rupees(x: float) -> str:
    return f"₹{x:,.2f}"


def build_facts(pkg: ReferralPackage, max_facts: int = 40) -> list[Fact]:
    """Numbered facts from the package (order: account, triggers, money, bank, customer)."""
    raw: list[Fact] = []
    a = pkg.account
    raw.append(
        Fact(
            "",
            f"Account {pkg.account_id} ({a['account_type']}, occupation "
            f"{a['occupation']}, declared annual income {_rupees(a['declared_income'])}) "
            f"was opened on {a['open_date']}.",
            [a["declared_income"]],
            [a["open_date"]],
            [pkg.account_id],
        )
    )
    for c in pkg.complaints:
        amount, day = float(c["reported_amount"]), c["txn_ts"][:10]
        to = c.get("first_mule_acct", "")
        raw.append(
            Fact(
                "",
                f"Police complaint {c['request_id']}: victim account {c['victim_acct']} "
                f"reported {_rupees(amount)} paid to account {to} on {day} "
                f"(transaction {c['txn_id']}).",
                [amount],
                [day],
                [c["victim_acct"], to] if to else [c["victim_acct"]],
            )
        )
    for x in pkg.alerts:
        raw.append(
            Fact(
                "",
                f"The bank's detection model scored the account {x['score']:.2f} on "
                f"{x['alert_date'][:10]}.",
                [],
                [x["alert_date"][:10]],
                [pkg.account_id],
            )
        )
    for p in pkg.trace_paths:
        raw.append(
            Fact(
                "",
                f"Fund trace for {p['request_id']}: "
                + " -> ".join(p["trace_path"])
                + f" (confidence {p['confidence']:.2f}).",
                [],
                [],
                list(p["trace_path"]),
            )
        )
    for t in pkg.transactions:
        day = t.ts[:10]
        raw.append(
            Fact(
                "",
                f"On {day} account {t.from_acct} paid {_rupees(t.amount)} to "
                f"{t.to_acct} by {t.channel} (transaction {t.txn_id}).",
                [t.amount],
                [day],
                [t.from_acct, t.to_acct],
            )
        )
    for h in pkg.hold_ledger:
        day = h["placed_at"][:10]
        raw.append(
            Fact(
                "",
                f"A debit hold of {_rupees(h['amount'])} was placed on {day} for "
                f"{h['source_id']}; its status is {h['status']}.",
                [h["amount"]],
                [day],
                [pkg.account_id],
            )
        )
    for name, due in pkg.deadlines.items():
        raw.append(
            Fact("", f"The {name.replace('_', ' ')} deadline was {due[:10]}.", [], [due[:10]])
        )
    for e in pkg.timeline:
        if e["action"] in (
            "NOTIFIED->AWAITING_EXPLANATION",
            "REMINDER_SENT",
            "REFERRED->EDD_IN_PROGRESS",
        ):
            what = {
                "NOTIFIED->AWAITING_EXPLANATION": "The customer was notified and asked to "
                "explain",
                "REMINDER_SENT": "A reminder was sent to the customer",
                "REFERRED->EDD_IN_PROGRESS": "The case was referred to the police and enhanced "
                "due diligence started",
            }[e["action"]]
            raw.append(Fact("", f"{what} on {e['ts'][:10]}.", [], [e["ts"][:10]]))
    if pkg.customer_explanation:
        day = pkg.customer_explanation["received_at"][:10]
        raw.append(
            Fact(
                "",
                f"The customer gave an explanation on {day} (text below, unverified).",
                [],
                [day],
                untrusted=str(pkg.customer_explanation["text"]),
            )
        )
    else:
        raw.append(Fact("", "No explanation was received from the customer in time."))
    edd = {True: "satisfactory", False: "not satisfactory", None: "not complete"}[
        pkg.edd_satisfactory
    ]
    raw.append(Fact("", f"Enhanced due diligence is {edd}; the case status is {pkg.state}."))
    facts = raw[:max_facts]
    for i, f in enumerate(facts, start=1):
        f.fact_id = f"F{i:02d}"
    return facts


def escape(text: str) -> str:
    """Untrusted text cannot open or close tags or forge fact ids."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\[(F\d{2})", r"(\1", text)


def build_messages(facts: list[Fact], version: str = "v1") -> list[dict[str, str]]:
    """System prompt + numbered facts; customer text in escaped untrusted blocks."""
    system = (PROMPTS / f"str_{version}.txt").read_text()
    lines = ["Facts:"]
    for f in facts:
        lines.append(f"{f.fact_id}: {f.text}")
        if f.untrusted is not None:
            lines.append(f'<untrusted_customer_text fact="{f.fact_id}">')
            lines.append(escape(f.untrusted))
            lines.append("</untrusted_customer_text>")
    lines.append("\nWrite the narrative now, one sentence per line, each ending with [Fxx].")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}]


def split_sentences(text: str) -> list[str]:
    """One sentence per line (or per full stop), headings and bullets dropped."""
    out = []
    for line in text.splitlines():
        line = line.strip().lstrip("-*0123456789. ").strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"(?<=[.!?\]])\s+(?=[A-Z₹])", line)
        out += [p.strip() for p in parts if p.strip()]
    return out


def _amounts(text: str) -> list[float]:
    return [float(m.replace(",", "")) for m in AMOUNT.findall(text)]


def check_sentence(sentence: str, facts: dict[str, Fact]) -> dict[str, Any]:
    """Cited? Known ids only? Amounts, dates, accounts all in the cited facts?"""
    ids = [i.strip() for group in CITATION.findall(sentence) for i in group.split(",")]
    problems = [f"unknown fact {i}" for i in ids if i not in facts]
    cited = [facts[i] for i in ids if i in facts]
    body = CITATION.sub("", sentence)
    allowed_amounts = {round(a, 2) for f in cited for a in f.amounts}
    problems += [
        f"amount {a} not in cited facts"
        for a in _amounts(body)
        if not any(abs(a - b) <= 1.0 for b in allowed_amounts)
    ]
    allowed_dates = {d for f in cited for d in f.dates}
    problems += [
        f"date {d} not in cited facts" for d in DATE.findall(body) if d not in allowed_dates
    ]
    allowed_accounts = {x for f in cited for x in f.accounts} | {
        x for f in cited for x in ACCOUNT.findall(f.text)
    }
    problems += [
        f"account {x} not in cited facts"
        for x in ACCOUNT.findall(body)
        if x not in allowed_accounts
    ]
    if not ids:
        problems.append("no citation")
    return {"sentence": sentence, "cited": bool(ids), "ids": ids, "problems": problems}


def check_note_adapter(sentences: list[str], facts: list[Fact]) -> list[str]:
    """aml-pipeline `check_note` on the draft: facts become its evidence rows (ADR-043)."""
    from mule_sop._compat.pipeline import check_note

    rows = []
    for f in facts:
        number = int(f.fact_id[1:])
        accounts = f.accounts or [""]
        amount = f.amounts[0] if f.amounts else 0.0
        rows.append(
            {
                "transaction_id": number,
                "from_account": accounts[0],
                "to_account": accounts[-1],
                "amount_paid": amount,
                "amount_received": amount,
                "payment_currency": "Rupee",
                "time": (f.dates[0] if f.dates else ""),
            }
        )
        for extra in f.amounts[1:]:
            rows.append(
                rows[-1]
                | {"transaction_id": number + 1000, "amount_paid": extra, "amount_received": extra}
            )
    evidence = {"alert_transaction": rows[0], "linked_transactions": rows[1:]}
    # check_note reads every decimal as money; scores and confidences are not money
    text = [SCORE.sub(r"\1 <score>", CITATION.sub("", s)).replace("₹", "") for s in sentences]
    cited = [i.strip() for s in sentences for g in CITATION.findall(s) for i in g.split(",")]
    ids = sorted({int(i[1:]) for i in cited if int(i[1:]) <= len(facts)})
    known = {x for f in facts for x in f.accounts}
    named = sorted({x for s in text for x in ACCOUNT.findall(s) if x in known})
    note = {
        "cited_txn_ids": ids,
        "key_accounts": named,
        "red_flags": text,
        "investigator_questions": [],
        "reason": "",
    }
    return [str(v) for v in check_note(note, evidence)]


GROUNDS_FACTS = ("Police complaint", "The bank's detection", "Fund trace", "A debit hold",
                 "No explanation", "The customer gave", "Enhanced due diligence")  # fmt: skip


def template_grounds(facts: list[Fact]) -> list[str]:
    """Fallback grounds summary: up to 5 key facts as cited sentences."""
    keys = [f for f in facts if f.text.startswith(GROUNDS_FACTS)]
    return template_sentences(keys[:5])


def template_sentences(facts: list[Fact]) -> list[str]:
    """Fallback: one cited sentence per fact (customer text summarised, never quoted)."""
    out = []
    for f in facts:
        text = f.text.replace(" (text below, unverified)", "")
        out.append(f"{text.rstrip('.')}. [{f.fact_id}]")
    return out


class ContextOverflow(RuntimeError):
    """The prompt or reply hit `num_ctx`; Ollama would truncate silently."""


def ollama_request(messages: list[dict[str, str]], model: str, s: StrSettings) -> dict[str, Any]:
    """An /api/chat body: small context and unload-after-reply for an 8 GB laptop."""
    return {
        "model": model,
        "messages": messages,
        "stream": False,
        "keep_alive": s.keep_alive,
        "options": {"num_ctx": s.num_ctx},
    }


def ollama_chat_fn(s: StrSettings, host: str, timeout: float = 1800) -> Chat:
    """Local Ollama chat (ADR-004) with `num_ctx` and `keep_alive` from `configs/str.yaml`."""

    def call(messages: list[dict[str, str]]) -> str:
        body = json.dumps(ollama_request(messages, s.model, s)).encode("utf-8")
        req = urllib.request.Request(
            host.rstrip("/") + "/api/chat", data=body, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as reply:
            data = json.loads(reply.read().decode("utf-8"))
        used = int(data.get("prompt_eval_count", 0)) + int(data.get("eval_count", 0))
        if data.get("done_reason") == "length" or used >= s.num_ctx:
            raise ContextOverflow(f"{used} tokens used of num_ctx {s.num_ctx}")
        return str(data["message"]["content"])

    return call


def draft_str(pkg: ReferralPackage, s: StrSettings, chat: Chat | None) -> Draft:
    """Template facts section + grounds from the LLM (template grounds if unavailable)."""
    facts = build_facts(pkg, s.max_facts)
    by_id = {f.fact_id: f for f in facts}
    t0 = time.time()
    raw, source, model = "", "template", None
    if chat is not None:
        try:
            raw = chat(build_messages(facts, s.prompt_version))
            source, model = "llm", s.model
        except (OSError, ContextOverflow):  # unreachable or truncated: template grounds
            raw = ""
    grounds = split_sentences(raw) if source == "llm" else template_grounds(facts)
    seconds = time.time() - t0
    checks = [check_sentence(x, by_id) for x in grounds]
    violations = check_note_adapter(grounds, facts)
    return Draft(
        s.label,
        template_sentences(facts),
        grounds,
        source,
        model,
        seconds,
        checks,
        violations,
        raw,
    )


def to_markdown(draft: Draft, pkg: ReferralPackage) -> str:
    """The draft for the analyst: label, grounds (flagged sentences highlighted), facts."""
    who = "LLM " + str(draft.model) if draft.source == "llm" else "template (LLM unavailable)"
    lines = [
        f"# STR narrative draft - {pkg.case_id}",
        "",
        f"> {draft.label}",
        "",
        f"## Grounds of suspicion (written by {who}; check every sentence)",
        "",
    ]
    for c in draft.checks:
        if c["problems"]:
            lines.append(f"- **[CHECK: {'; '.join(c['problems'])}]** {c['sentence']}")
        else:
            lines.append(f"- {c['sentence']}")
    if draft.check_note_violations:
        lines += ["", "aml-pipeline check_note: " + "; ".join(draft.check_note_violations)]
    lines += ["", "## Facts (template, each sentence cites its fact)", ""]
    lines += [f"- {x}" for x in draft.facts_section]
    return "\n".join(lines) + "\n"
