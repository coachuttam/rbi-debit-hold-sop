"""Final report docs from saved outputs: `python -m mule_sop.report_docs` (Step 12).

Writes docs/REPORT.md, docs/MODEL_CARD.md and docs/CLAIMS.md. Every number is read from a
saved output file (JSON metrics or a generated report table) and printed with its source file
and section; none is typed here. Rerun after any evaluation rerun.
"""

from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mule_sop.app.data import pretty, section, totals
from mule_sop.config import Settings
from mule_sop.tracing.hold import inr

DOCS = Path("docs")


@dataclass
class Src:
    """Loads saved outputs and records every file + section a number was taken from."""

    out: Path
    used: list[str] = field(default_factory=list)
    read: set[str] = field(default_factory=set)  # every output file a number came from

    def cite(self, file: str, part: str) -> str:
        ref = f"`outputs/{file}` § {part}"
        self.used.append(ref)
        return ref

    def json(self, file: str) -> Any:
        self.read.add(file)
        return json.loads((self.out / file).read_text())

    def text(self, file: str) -> str:
        self.read.add(file)
        return (self.out / file).read_text()

    def block(self, file: str, heading: str) -> str:
        """A report section verbatim, without its heading line."""
        body = section(self.text(file), heading)
        if body is None:
            raise KeyError(f"section {heading!r} not in outputs/{file}")
        return body.split("\n", 1)[1].strip()

    def row(self, file: str, heading: str, label: str) -> list[str]:
        """The cells of the table row starting with `label` in a report section."""
        for line in self.block(file, heading).splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells and cells[0] == label:
                return cells[1:]
        raise KeyError(f"row {label!r} not in outputs/{file} § {heading}")

    def header(self, file: str, heading: str) -> list[str]:
        line = next(x for x in self.block(file, heading).splitlines() if x.startswith("|"))
        return [c.strip() for c in line.strip("|").split("|")][1:]


def mean(values: list[float]) -> float:
    return statistics.mean(values)


def per_seed(runs: list[dict[str, Any]], *path: str) -> list[float]:
    out = []
    for r in runs:
        x: Any = r
        for k in path:
            x = x.get(k, 0) if isinstance(x, dict) else 0
        out.append(float(x or 0))
    return out


def lakh(v: float) -> str:
    return f"₹{v / 1e5:.1f}L"


def numbers(s: Src) -> dict[str, Any]:
    """Every headline number, each with its citation."""
    n: dict[str, Any] = {}
    w = s.json("workflow/metrics.json")
    wc = s.cite("workflow/metrics.json", "normal / stress / no_reminders runs (seeds 42-46)")
    normal, stress, plain = w["normal"], w["stress"], w["no_reminders"]
    g = per_seed(normal, "genuine_held_day90")
    n["wf"] = {
        "cite": wc,
        "genuine_mean": lakh(mean(g)), "genuine_min": lakh(min(g)), "genuine_max": lakh(max(g)),
        "genuine_seeds": ", ".join(lakh(x) for x in g),
        "release_days": f"{mean(per_seed(normal, 'genuine_explained_release_days')):.1f}",
        "missed": f"{mean(per_seed(normal, 'missed_total')):.0f}",
        "stress_missed": f"{mean(per_seed(stress, 'missed_total')):.1f}",
        "late_none_without": f"{mean(per_seed(plain, 'genuine_late_or_none')):.1f}",
        "late_none_with": f"{mean(per_seed(normal, 'genuine_late_or_none')):.1f}",
        "genuine_without": lakh(mean(per_seed(plain, "genuine_held_day90"))),
        "released": f"{mean(per_seed(normal, 'states', 'RELEASED')):.1f}",
        "continued": f"{mean(per_seed(normal, 'states', 'CONTINUED_BY_ORDER')):.1f}",
        "inoperative": f"{mean(per_seed(normal, 'states', 'INOPERATIVE_RULES')):.1f}",
        "mule_released": lakh(mean(per_seed(normal, "inr_by_group", "mule", "released"))),
        "holds": f"{mean(per_seed(normal, 'holds_placed')):.0f}",
        "cases": f"{mean(per_seed(normal, 'cases')):.0f}",
    }  # fmt: skip
    tf = "tracing/fresh_seeds/report.md"
    rules = "Rules vs naive baseline"
    cols = s.header(tf, rules)
    p, naive = cols.index("proportional"), cols.index("naive_baseline")

    def tr(label: str) -> tuple[str, str]:
        cells = s.row(tf, rules, label)
        return cells[p], cells[naive]

    n["tr"] = {
        "cite": s.cite(tf, "Rules vs naive baseline (seeds 100-109)"),
        "capture": tr("stolen money held ÷ still in system"),
        "innocent_accounts": tr("innocent accounts held"),
        "flagged": tr("... of which flagged likely innocent (review)"),
        "innocent_inr": tr("innocent ₹ held"),
        "total_inr": tr("total ₹ held"),
        "pass_cite": s.cite(tf, "Re-validation on fresh seeds (ADR-046)"),
        "pass_line": s.block(tf, "Re-validation on fresh seeds").splitlines()[0],
    }
    sens = s.json("sensitivity/metrics.json")
    delay = sens["assumptions"]["request_delay_hours"]["levels"]
    n["sens"] = {
        "cite": s.cite("sensitivity/report.md", "Claims we can make (seeds 42-46)"),
        "claims": pretty(s.block("sensitivity/report.md", "Claims we can make"), "h"),
        "delay_cite": s.cite("sensitivity/metrics.json", "assumptions.request_delay_hours"),
        "capture_by_delay": {
            lv: f"{mean([r['capture'] for r in runs]):.0%}" for lv, runs in delay.items()
        },  # fmt: skip
        "flags": {k: v["flags"] for k, v in sens["assumptions"].items()},
        "flags_cite": s.cite("sensitivity/metrics.json", "assumptions.*.flags"),
    }
    conf, powr = s.json("detection/gnn_confirm.json"), s.json("detection/gnn_powered.json")
    c = conf["gain"]
    n["gnn"] = {
        "confirm_cite": s.cite("detection/gnn_confirm.json", "gain (seeds 67-89)"),
        "confirm": f"{c['gain']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}]",
        "confirm_base": f"{conf['pooled']['fused_no_gnn']:.3f}",
        "confirm_arm": f"{conf['pooled']['c_fused_rank_gnn']:.3f}",
        "powered_cite": s.cite("detection/gnn_powered.json", "gain, pooled (seeds 44-66)"),
        "powered_a": "{gain:+.3f} [{lo:+.3f}, {hi:+.3f}]".format(**powr["gain"]["a_fused_gnn"]),
        "powered_b": "{gain:+.3f} [{lo:+.3f}, {hi:+.3f}]".format(**powr["gain"]["b_rank_average"]),
        "pooled_a": f"{powr['pooled']['a_fused_gnn']:.3f}",
        "pooled_fused": f"{powr['pooled']['fused_no_gnn']:.3f}",
    }
    det = s.text("detection/report.md")
    sim_part, ibm_part = det.split("## IBM-only track")
    auc = re.compile(r"construction probe.*?AUC ([\d.]+ ± [\d.]+)")
    head = "Headline: median days from first credit to flag (0.5%)"
    n["det"] = {
        "probe_sim": auc.search(sim_part).group(1),  # type: ignore[union-attr]
        "probe_ibm": auc.search(ibm_part).group(1),  # type: ignore[union-attr]
        "probe_cite": s.cite("detection/report.md", "Leakage probes (both tracks)"),
        "sim_recall": _row_in(sim_part, "recall (all mules)"),
        "ibm_recall": _row_in(ibm_part, "recall (all mules)"),
        "ibm_precision": _row_in(ibm_part, "precision (flagged accounts that are mules)"),
        "ibm_fp_normal": _row_in(ibm_part, "FP rate, normal"),
        "cite_sim": s.cite("detection/report.md", f"All-simulated track › {head}"),
        "cite_ibm": s.cite("detection/report.md", f"IBM-only track › {head}; By budget"),
    }
    st = s.json("str/metrics.json")
    llm, tmpl = st["llm"], st["template"]
    inj = st["injections"]
    n["str"] = {
        "cite": s.cite("str/metrics.json", "llm, template, injections"),
        "model": st["model"],
        "drafts": f"{llm['drafts']:.0f}",
        "pass": f"{llm['drafts_pass_checks']:.0%}",
        "pass_template": f"{tmpl['drafts_pass_checks']:.0%}",
        "flagged": f"{llm['grounds_flagged']:.0%}",
        "cited": f"{llm['sentences_cited']:.0%}",
        "check_note": f"{llm['drafts_pass_check_note']:.0%}",
        "seconds": f"{llm['seconds_median']:.0f}",
        "ready": f"{llm['ready_median']:.0f}",
        "injections": f"{sum(i['passed'] for i in inj)} / {len(inj)}",
    }
    meta = s.json("app/meta.json")
    req = s.json("app/demo_request.json")
    assert req["request_id"] == meta["demo"]["late_request_id"]
    ours, nv = totals(req["late"]["ours"]), totals(req["late"]["naive"], review_step=False)
    n["demo"] = {
        "cite": s.cite("app/demo_request.json", f"{req['request_id']} › late (day "
                       f"{meta['demo']['late_days']})"),  # fmt: skip
        "days": meta["demo"]["late_days"],
        "naive_innocent": f"{nv['innocent_accounts']:.0f}", "naive_inr": inr(nv["innocent_inr"]),
        "ours_review": f"{ours['innocent_flagged']:.0f}", "ours_held_innocent":
        f"{ours['innocent_held']:.0f}", "ours_held": inr(ours["held_inr"]),
        "ratio_ours": f"{ours['held_inr'] / req['reported_amount']:.2f}×",
        "ratio_naive": f"{nv['held_inr'] / req['reported_amount']:.2f}×",
    }  # fmt: skip
    return n


def _row_in(text: str, label: str) -> list[str]:
    """First table row with this label in a block of report text (the headline table)."""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and cells[0] == label:
            return cells[1:]
    raise KeyError(label)


def report(n: dict[str, Any]) -> str:
    w, t, sens, g, d, st, demo = (n[k] for k in ("wf", "tr", "sens", "gnn", "det", "str", "demo"))
    delay = " / ".join(f"{v} at {pretty(k, 'h')}" for k, v in sens["capture_by_delay"].items())
    return f"""# Mule SOP Module — RBI debit-hold workflow for AML platforms: final report

*Generated by `python -m mule_sop.report_docs` from saved outputs; every number cites its
file and section. Synthetic data only. Prototype, not certified for compliance.*

## 1. Problem

The RBI's Know Your Customer Second Amendment Directions, 2026 (RBI/2026-27/311,
DoR.AML.REC.No.263; effective 1 Jul 2027) turn a suspicious-account alert into a
legal clock (clause 68). A hold needs a high degree of suspicion and higher-level approval
(68(2)). The customer must be told (68(3)) and has 7 days from the hold to explain. With no
response 7 days after the notice, the bank reports to the Jurisdictional Police Authority
(68(4)). A decision is due 7 days after an explanation (68(4)). On day 31 after the referral,
the hold is released only if no direction arrived and enhanced due diligence (EDD) is
satisfactory; otherwise it continues under inoperative-account rules (68(8)). Records are
kept 5 years (50(1A)). Detection tools score accounts; none we found runs this response.
Clause-by-clause mapping: `docs/REGULATORY.md`.

## 2. What was built

An add-on module for AML platforms (such as AMLOCK), run end to end on a laptop:
- **A, B:** detection (LightGBM behaviour model, logistic-regression fusion, profile check).
- **C:** fund tracing (proportional rule) and a hold calculator with a likely-innocent
  review flag.
- **D:** an SOP engine that enforces the 68(x) clocks, maker-checker approval, per-complaint
  hold lines, authority directions and the day-31 rule.
- **E:** customer notices.
- **F:** a hash-chained audit store with a 50(1A) record export.
- **G:** referral packages and hybrid STR drafts from a local LLM, with every sentence checked.
- **H:** grievances with a 68(9) MIS.
- **Demo:** an offline Streamlit app.

Design and decisions: `docs/DESIGN.md`, `docs/DECISIONS.md` (ADR-001 to ADR-050).

## 3. Evaluation design

- **Synthetic worlds:** a mule-lifecycle simulator, plus a capped sample of IBM's HI-Small
  AML data for the detection IBM track. Every rate below is on synthetic data.
- **Pre-registration:** each test of a choice was written into `docs/DECISIONS.md` before any
  code ran. This covers the GNN tests (ADR-044), the tracing re-validation and the
  sensitivity flag rule (ADR-046).
- **Fresh seeds:**
  - Tracing defaults were chosen on seeds 42-46 and re-checked on fresh seeds 100-109.
  - GNN gains were confirmed on fresh seeds 67-89, after seeds 44-66 had been seen.
- **Clustered bootstrap:** GNN recall gains use a 95% percentile bootstrap that resamples
  mule accounts, clustered by account, so a mule in several seeds counts once per draw.
- **Common random numbers:** in the 90-day simulation, each case's reply, EDD result and police
  direction come from a generator keyed by (seed, case) (ADR-050). Arms compared on the same
  seeds, such as with and without reminders, see the same draws.
- **Sensitivity:** one simulator assumption at a time, with a pre-registered flag rule for
  results that depend heavily on one assumption.

## 4. Results

**Tracing vs naive tracing** (fresh seeds 100-109; {t['cite']}):

| | Proportional | Naive |
|---|---|---|
| Stolen money held ÷ still in system | {t['capture'][0]} | {t['capture'][1]} |
| Innocent accounts held | {t['innocent_accounts'][0]} | {t['innocent_accounts'][1]} |
| … flagged likely innocent (review) | {t['flagged'][0]} | {t['flagged'][1]} |
| Innocent ₹ held | {t['innocent_inr'][0]} | {t['innocent_inr'][1]} |
| Total ₹ held | {t['total_inr'][0]} | {t['total_inr'][1]} |

{t['pass_line']} ({t['pass_cite']})

**Capture depends on the police request delay:** {delay} ({sens['delay_cite']}).

**Late police request in the demo** (day {demo['days']}; {demo['cite']}): naive tracing
freezes {demo['naive_innocent']} innocent accounts ({demo['naive_inr']}) and holds
{demo['ratio_naive']} the reported amount. Ours holds {demo['ours_held']} ({demo['ratio_ours']})
and sends {demo['ours_review']} innocent accounts to review instead of holding them
({demo['ours_held_innocent']} innocent accounts held).

**90-day SOP** (seeds 42-46, normal staff; {w['cite']}):
- **Volume:** {w['cases']} cases and {w['holds']} holds a seed; {w['missed']} deadlines
  missed. In a stress run with late staff, {w['stress_missed']} are missed.
- **End states:** {w['released']} released, {w['continued']} continued by order,
  {w['inoperative']} under inoperative-account rules (mean a seed).
- **Genuine customers:** those who explained are released in a median of {w['release_days']}
  days. Genuine ₹ held at day 90 averages {w['genuine_mean']}, but the per-seed values are
  {w['genuine_seeds']}. Quote it as the range {w['genuine_min']} to {w['genuine_max']}. It
  depends on which genuine accounts draw a police "continue" order.
- **Reminders** (paired by seed through common random numbers): genuine customers with no or
  late reply fall from {w['late_none_without']} to {w['late_none_with']}, and genuine ₹ at
  day 90 falls from {w['genuine_without']} to {w['genuine_mean']}.

**Claims** (generated; {sens['cite']}):

{sens['claims']}

**STR drafts** ({st['cite']}):
- **Volume:** {st['drafts']} cases on the local model `{st['model']}`.
- **Checks:** {st['pass']} of the hybrid drafts pass every sentence check plus aml-pipeline's
  `check_note` (template-only: {st['pass_template']}). {st['flagged']} of the LLM grounds
  sentences are flagged for the analyst; {st['cited']} cite a fact.
- **Prompt injection:** {st['injections']} tests passed.
- **Speed:** a median draft takes {st['seconds']} s.

## 5. Negative results

- **The GNN added no measurable recall over fusion.**
  - On seeds 44-66, the weighted GNN arm's gain over behaviour was {g['powered_a']}, but fusion
    without the GNN scored the same ({g['pooled_fused']} vs {g['pooled_a']}).
  - The fresh-seed confirmatory test (seeds 67-89) of fusion plus a rank-averaged GNN gained
    {g['confirm']} in pooled recall at 0.5%: the CI includes 0, so no claim
    ({g['confirm_cite']}; {g['powered_cite']}).
  - The GNN stays off and is deferred (ADR-045).
- **Simulated-track detection rates are not claimed.** A probe using only the simulator's planted
  timing predicts mules with AUC {d['probe_sim']} on the simulated track ({d['probe_ibm']} on
  the IBM track; {d['probe_cite']}). Simulated-track detection rates mostly measure the
  simulator's construction. On the IBM track, fused recall at 0.5% is {d['ibm_recall'][2]}
  ({d['cite_ibm']}).

## 6. Limitations

- **Data:** synthetic throughout. Behaviour rates (replies, police orders, EDD) are
  assumptions; the sensitivity flags name the results that depend on them
  ({sens['flags_cite']}).
- **External score slot not connected:** the slot for MuleHunter or similar exists
  (`fusion.components.external`), but no score is supplied; no result here contains an
  external component.
- **Simulated ledger:** it ignores holds, so held money can still leave in the data. In
  production, core banking enforces the hold.
- **Audit log:** tamper-evident, not tamper-proof (unkeyed SHA-256 chain).
- **Notebook:** the Colab notebook's downloads aren't pinned (`notebooks/README.md`).
- **STR model:** `{st['model']}` was trained for typology notes, not STRs (see
  `docs/MODEL_CARD.md`). The STR format is not yet aligned with FIU-IND.

## 7. Roadmap

- **Legacy-hold review** (footnote 1): a bulk review screen over holds placed before the SOP.
- **Multi-level nodal officers** (68(9)(i)): Regional, Zonal and Head Office; the prototype
  has one.
- **Keyed audit chain:** HMAC with an external key, plus WORM storage or external anchoring.
- **MuleHunter.AI integration:** connect its score to the external score slot (not connected today).
- **GNN fine-tune on a graph we can trust** (deferred, ADR-045).
"""


def model_card(n: dict[str, Any]) -> str:
    d, st = n["det"], n["str"]
    return f"""# Model card

*Generated by `python -m mule_sop.report_docs` from saved outputs. Synthetic data only.*

## Behaviour model (component A)

- **What:** a LightGBM classifier on account-day behaviour features (velocity, fan-in,
  pass-through, new partners, timing). Trained per seed on train dates only; scores are
  reported at fixed alert budgets (0.1%, 0.5%, 1% of active accounts a day).
- **Intended use:** ranking accounts for analyst review and a proposed hold. It never places a
  hold by itself (maker-checker, ADR-003).
- **Results:**
  - Simulated track: recall {d['sim_recall'][1]}, behaviour only, 0.5% budget
    ({d['cite_sim']}).
  - IBM track: recall {d['ibm_recall'][1]}, precision {d['ibm_precision'][1]}
    ({d['cite_ibm']}).
- **Caveat:** on the simulated track, a timing-only probe scores AUC {d['probe_sim']}
  ({d['probe_cite']}), so simulated-track rates are not evidence of real-world skill. Use the
  IBM track for any claim.
- **Not for:** final decisions, real customer data without revalidation, any other
  jurisdiction's rules.

## Fusion (logistic regression)

- **What:** a logistic regression over the out-of-fold component scores (behaviour, rules,
  profile check), fitted on train dates. The GNN is off (ADR-044/045).
- **Results:** IBM track, fused recall {d['ibm_recall'][2]} and precision
  {d['ibm_precision'][2]} at 0.5%; false-positive rate on normal accounts
  {d['ibm_fp_normal'][7]} ({d['cite_ibm']}).
- **External score:** the slot (`fusion.components.external`) exists for MuleHunter or similar,
  but no score is supplied, so fusion and every result here run without it. The app shows the
  fused score as the "detection score" and the external score as "not connected".

## STR drafting LLM: `{st['model']}`

- **What:** a local fine-tuned model from aml-pipeline, run through Ollama. **It was trained
  to write typology notes for alerts, not STRs.** Here it writes only the 3-5 sentence
  "grounds of suspicion". The facts section is a template.
- **Guardrails:** every sentence must cite a fact id. Amounts, dates and accounts must appear
  in the cited facts. aml-pipeline's `check_note` runs on the result. Customer text is
  escaped and marked untrusted.
- **Results** ({st['cite']}):
  - **Checks:** {st['pass']} of {st['drafts']} hybrid drafts pass every check
    (template-only: {st['pass_template']}).
  - **Flagged sentences:** {st['flagged']} of the grounds sentences are flagged; {st['cited']}
    are cited; {st['check_note']} pass `check_note`.
  - **Prompt injection:** {st['injections']} tests passed.
  - **Speed:** median {st['seconds']} s a draft on the 8 GB laptop.
- **Use:** a draft for an analyst to edit. Flagged sentences are highlighted. Never filed
  without human review. The STR format is not aligned with FIU-IND.
"""


def claims(n: dict[str, Any]) -> str:
    w, t, sens, g, d, st, demo = (n[k] for k in ("wf", "tr", "sens", "gnn", "det", "str", "demo"))
    flags = sens["flags"]
    dep = sorted({f.split(":")[0] for fl in flags.values() for f in fl})
    rows = [
        ("Proportional tracing holds far fewer innocent accounts than naive tracing",
         f"{t['innocent_accounts'][0]} vs {t['innocent_accounts'][1]} a seed",
         "requests reach the bank 2-72 h after the payment; fresh seeds 100-109; magnitude "
         "depends on the assumptions (see the flags below)", t["cite"], "yes"),
        ("Innocent money held stays about ₹0", f"proportional {t['innocent_inr'][0]} a seed",
         "fresh seeds 100-109; also about ₹0 at every sensitivity level "
         f"({sens['cite']})", t["cite"], "no"),
        ("Capture depends on how late the police request arrives",
         " / ".join(sens["capture_by_delay"].values()),
         "request delay 2-24 / 2-72 / 72-168 h; always quote with the delay",
         sens["delay_cite"], "yes"),
        ("Late request: naive freezes innocent merchants, ours sends them to review",
         f"{demo['naive_innocent']} frozen ({demo['naive_inr']}) vs {demo['ours_review']} "
         f"sent to review, {demo['ours_held_innocent']} held",
         f"one demo request, day {demo['days']}, seed 42", demo["cite"], "yes"),
        ("Genuine customers who explain are released quickly",
         f"median {w['release_days']} days", "simulated staff act within policy; seeds 42-46",
         w["cite"], "no"),
        ("No SOP deadline missed under compliant staff", f"{w['missed']} missed",
         f"simulated staff act within policy; a stress run with late staff misses "
         f"{w['stress_missed']}", w["cite"], "yes (staff behaviour)"),
        ("Reminders cut genuine non- or late replies",
         f"{w['late_none_without']} → {w['late_none_with']} a seed",
         "assumed reminder effects (configs/workflow_sim.yaml); paired seeds (CRN)",
         w["cite"], "yes"),
        ("Genuine-customer money held at day 90", f"{w['genuine_min']} to {w['genuine_max']} "
         "a seed", "range only, never a point; driven by random police orders",
         w["cite"], "yes"),
        ("STR drafts: every LLM sentence checked; injection payloads not obeyed",
         f"{st['pass']} drafts pass; {st['injections']} injection tests", "20 synthetic cases",
         st["cite"], "no"),
        ("Detection, IBM track", f"fused recall {d['ibm_recall'][2]} at 0.5%",
         "capped HI-Small sample, IBM laundering labels", d["cite_ibm"], "no"),
    ]  # fmt: skip
    table = "\n".join(f"| {c} | {num} | {cond} | {src} | {a} |" for c, num, cond, src, a in rows)
    return f"""# Claims

*Generated by `python -m mule_sop.report_docs` from saved outputs; each number cites its
file and section. Synthetic data only.*

"Assumption-dependent" = yes means the number moves with a simulator assumption. Quote it
with its condition, never alone.

| Claim | Number | Condition / assumption | Source | Assumption-dependent |
|---|---|---|---|---|
{table}

**Flagged by the sensitivity rule** (each moves over 50% with one assumption;
{sens['flags_cite']}): {", ".join(dep)}. "Tracing innocent ₹ held" is flagged only
because its base value is rounding-level, so a few rupees move it by a large share (ADR-046);
the "about ₹0" claim stands.

## Retired claims (do not use)

- **"The GNN improves detection":** no measurable gain over fusion on fresh seeds
  ({g['confirm']}; {g['confirm_cite']}).
- **Simulated-track detection rates** (recall {d['sim_recall'][2]} fused): a timing-only probe
  scores AUC {d['probe_sim']} ({d['probe_cite']}).
- **Capture as one number:** replaced by capture by request delay.
- **"About one innocent account" as a fixed number:** it depends on victims per mule and
  request delay. Use the naive comparison instead.
- **A single genuine ₹-at-day-90 figure:** replaced by the per-seed range.
- **"Held 1.0× the reported amount":** rounded. The exact ratio is {demo['ratio_ours']}
  ({demo['cite']}).
"""


def main() -> None:
    s = Src(Path(Settings().output_dir))
    n = numbers(s)
    DOCS.mkdir(exist_ok=True)
    for name, text in (("REPORT.md", report(n)), ("MODEL_CARD.md", model_card(n)),
                       ("CLAIMS.md", claims(n))):  # fmt: skip
        (DOCS / name).write_text(text)
    print(f"wrote docs/REPORT.md, MODEL_CARD.md, CLAIMS.md from {len(set(s.used))} sources")


if __name__ == "__main__":
    main()
