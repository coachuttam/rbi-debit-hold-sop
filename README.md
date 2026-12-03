# Mule SOP Module — RBI debit-hold workflow for AML platforms

> **Synthetic data only.** Every account, transaction, complaint and result in this repository comes from a simulator or from IBM's public synthetic AML dataset. No real customer data. Research prototype, not certified for compliance and not for production use.

Docs: [Report](docs/REPORT.md) · [Claims](docs/CLAIMS.md) · [Model card](docs/MODEL_CARD.md) · [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Design](docs/DESIGN.md) · [Regulatory map](docs/REGULATORY.md) · [Decisions](docs/DECISIONS.md) · [Changelog](CHANGELOG.md)

## Live demo

- **Live demo:** https://rbi-debit-hold-sop.streamlit.app
- **Project site:** https://coachuttam.github.io/rbi-debit-hold-sop/

Start with Demo mode in the sidebar and click Next through the 9 steps (about 5 minutes).

## Problem

The RBI's Know Your Customer Second Amendment Directions, 2026 (RBI/2026-27/311, DoR.AML.REC.No.263; effective 1 Jul 2027) turn a suspicious-account alert into a legal clock (clause 68). A hold needs a high degree of suspicion and higher-level approval, and mechanical account-level holds are to be avoided. The customer must be told and has 7 days from the hold to explain. With no response 7 days after the notice, the bank refers the case to the Jurisdictional Police Authority. A decision is due 7 days after an explanation. On day 31 after the referral, the hold is released only if no direction has arrived and enhanced due diligence is satisfactory; otherwise it continues under inoperative-account rules. Records are kept 5 years.

Detection tools score accounts. This module runs the response: it turns a mule alert or a police request into a hold the bank can defend, without freezing innocent customers. It is designed as an add-on for AML platforms, reading from and placing holds through the bank's core banking system. Clause-by-clause mapping: [docs/REGULATORY.md](docs/REGULATORY.md).

## Architecture

![Architecture](docs/diagrams/architecture.png)

[Open the interactive diagram](https://coachuttam.github.io/rbi-debit-hold-sop/diagrams/architecture.html)

## SOP workflow

![SOP case lifecycle with RBI 311 clauses](docs/diagrams/workflow.png)

[Open the interactive diagram](https://coachuttam.github.io/rbi-debit-hold-sop/diagrams/workflow.html)

## Police-request dataflow

![Police request to hold: proportional trace and review](docs/diagrams/dataflow.png)

[Open the interactive diagram](https://coachuttam.github.io/rbi-debit-hold-sop/diagrams/dataflow.html)

Diagram sources (Archify JSON), interactive HTML and PNGs are in [docs/diagrams/](docs/diagrams/); every node cites the source line it is drawn from.

## What's built

| ID | Component | What it does | Folder |
| --- | --- | --- | --- |
| A | Detection | LightGBM behaviour model on account-day features | `src/mule_sop/detection` |
| B | Profile check | Onboarding and profile mismatch signals; logistic-regression fusion with A | `src/mule_sop/profile`, `src/mule_sop/detection` |
| C | Fund tracing + hold calculator | Proportional tracing of the victim's money; one hold line per account, capped at the balance, with a likely-innocent review flag | `src/mule_sop/tracing` |
| D | SOP engine | 68(x) clocks, maker-checker approval, per-complaint hold lines, authority directions, day-31 rule; all values from `configs/policy/` | `src/mule_sop/workflow` |
| E | Customer notices | Hold, decision, direction and outcome notices (SMS / letter) | `src/mule_sop/reporting` |
| F | Audit log | Hash-chained SQLite audit store; 50(1A) record export | `src/mule_sop/workflow` |
| G | Referral + STR draft | Referral package (no LLM) and hybrid STR draft from a local LLM, every sentence checked against facts | `src/mule_sop/reporting` |
| H | Grievances | Acknowledgement, resolution clock and 68(9) MIS | `src/mule_sop/workflow` |
| — | Simulator | Mule lifecycle, police requests, genuine look-alikes | `src/mule_sop/simulator` |
| — | Demo app | Streamlit app with a 9-step walkthrough; runs offline on localhost, or hosted on the committed demo bundle | `src/mule_sop/app` |

## Results

Copied from [docs/CLAIMS.md](docs/CLAIMS.md), which is generated from saved outputs; every number carries its condition and source file. Synthetic data only. Quote a number with its condition, never alone.

| Claim | Number | Condition / assumption | Source | Assumption-dependent |
|---|---|---|---|---|
| Proportional tracing holds far fewer innocent accounts than naive tracing | 2.8 ± 2.6 vs 41.3 ± 17.7 a seed | requests reach the bank 2-72 h after the payment; fresh seeds 100-109; magnitude depends on the assumptions (see the flags below) | `outputs/tracing/fresh_seeds/report.md` § Rules vs naive baseline (seeds 100-109) | yes |
| Innocent money held stays about ₹0 | proportional ₹0.0L ± 0.0L a seed | fresh seeds 100-109; also about ₹0 at every sensitivity level (`outputs/sensitivity/report.md` § Claims we can make (seeds 42-46)) | `outputs/tracing/fresh_seeds/report.md` § Rules vs naive baseline (seeds 100-109) | no |
| Capture depends on how late the police request arrives | 96% / 80% / 45% | request delay 2-24 / 2-72 / 72-168 h; always quote with the delay | `outputs/sensitivity/metrics.json` § assumptions.request_delay_hours | yes |
| Late request: naive freezes innocent merchants, ours sends them to review | 16 frozen (₹7.3L) vs 3 sent to review, 0 held | one demo request, day 7, seed 42 | `outputs/app/demo_request.json` § SIM-REQ000059 › late (day 7) | yes |
| Genuine customers who explain are released quickly | median 7.6 days | simulated staff act within policy; seeds 42-46 | `outputs/workflow/metrics.json` § normal / stress / no_reminders runs (seeds 42-46) | no |
| No SOP deadline missed under compliant staff | 0 missed | simulated staff act within policy; a stress run with late staff misses 47.2 | `outputs/workflow/metrics.json` § normal / stress / no_reminders runs (seeds 42-46) | yes (staff behaviour) |
| Reminders cut genuine non- or late replies | 16.6 → 11.0 a seed | assumed reminder effects (configs/workflow_sim.yaml); paired seeds (CRN) | `outputs/workflow/metrics.json` § normal / stress / no_reminders runs (seeds 42-46) | yes |
| Genuine-customer money held at day 90 | ₹0.6L to ₹14.0L a seed | range only, never a point; driven by random police orders | `outputs/workflow/metrics.json` § normal / stress / no_reminders runs (seeds 42-46) | yes |
| STR drafts: every LLM sentence checked; injection payloads not obeyed | 85% drafts pass; 10 / 10 injection tests | 20 synthetic cases | `outputs/str/metrics.json` § llm, template, injections | no |
| Detection, IBM track | fused recall 22.1 ± 11.5% at 0.5% | capped HI-Small sample, IBM laundering labels | `outputs/detection/report.md` § IBM-only track › Headline: median days from first credit to flag (0.5%); By budget | no |

**Tracing trade-off (synthetic data):** proportional tracing captures ≈80% of the stolen money still in the system (79.8% ± 2.1%) against 100% for naive tracing, which is the price of holding far fewer innocent accounts. Condition: requests reach the bank 2-72 h after the payment; fresh seeds 100-109; depends on the simulator's assumptions. Source: `outputs/tracing/fresh_seeds/report.md` § Rules vs naive baseline (seeds 100-109).

Full write-up: [docs/REPORT.md](docs/REPORT.md).

## Evaluation design

- **Synthetic worlds:** a mule-lifecycle simulator, plus a capped sample of IBM's HI-Small synthetic AML data for a second detection track.
- **Pre-registration:** each test of a design choice was written into [docs/DECISIONS.md](docs/DECISIONS.md) before code ran (GNN tests ADR-044; tracing re-validation and sensitivity flag rule ADR-046).
- **Fresh seeds:** tracing defaults were chosen on seeds 42-46 and re-checked on fresh seeds 100-109; GNN gains were confirmed on fresh seeds 67-89.
- **Clustered bootstrap:** GNN recall gains use a 95% percentile bootstrap clustered by mule account.
- **Common random numbers:** in the 90-day SOP simulation each case's reply, EDD result and police direction are drawn from a generator keyed by (seed, case, purpose), so compared arms see the same draws (ADR-050).
- **Sensitivity:** one simulator assumption at a time, with a pre-registered rule that flags results which move more than 50%.
- **Baselines:** naive (full-amount, every-hop) tracing and rule-based detection.

## Negative results

- **The GNN added no measurable recall over fusion.** The fresh-seed confirmatory test gave a gain whose confidence interval includes 0, so no claim; the GNN stays off (ADR-044, ADR-045).
- **Simulated-track detection rates are not claimed.** A probe using only the simulator's planted timing predicts mules almost perfectly, so detection rates on that track mostly measure the simulator. Only the IBM-track figure is quoted.
- **Several results depend on assumptions** (genuine-customer money held at day 90, mule money released, innocent accounts held by tracing). They are quoted only as ranges or with their condition; see the flags in [docs/CLAIMS.md](docs/CLAIMS.md).

## Limitations

- **Synthetic data throughout.** Customer reply rates, police orders and EDD outcomes are assumptions.
- **External score slot not connected:** the slot for MuleHunter or similar exists (`fusion.components.external`), but no score is supplied; the app shows "not connected", and no result contains an external component.
- **Simulated ledger:** it ignores holds, so held money can still leave in the data; in production core banking enforces the hold.
- **Audit log:** tamper-evident, not tamper-proof (unkeyed hash chain). Production needs a keyed chain plus WORM storage or external anchoring.
- **STR model:** `aml-student-typology2` was trained for typology notes, not STRs; the STR format is not yet aligned with FIU-IND.
- **One nodal officer level** (the directions describe Regional, Zonal and Head Office); legacy-hold review is not built.
- **Colab notebook:** its downloads are not pinned ([notebooks/README.md](notebooks/README.md)).

## Quick start

```bash
git clone https://github.com/coachuttam/rbi-debit-hold-sop.git
cd rbi-debit-hold-sop
uv venv --python 3.12.12 .venv && source .venv/bin/activate
uv pip install -e ".[dev,pipeline,app]"
scripts/link_old_repos.sh       # .pth link to ~/aml-pipeline (ADR-001)
scripts/link_libomp.sh          # macOS: LightGBM uses sklearn's bundled libomp (ADR-015)
cp .env.example .env            # edit paths; never commit .env
pytest -q                       # all tests must pass (exit code 0)

# Evaluations (synthetic data; large outputs are git-ignored)
python -m mule_sop.detection.run          # detection (A + B) vs rules, both tracks
python -m mule_sop.tracing.run            # tracing + hold calculator, seeds 42-46 (C)
python -m mule_sop.tracing.run --fresh    # pre-registered re-check on fresh seeds 100-109
python -m mule_sop.workflow.simulate      # 90-day SOP: normal, stress, no-reminder runs (D-H)
python -m mule_sop.sensitivity            # one assumption at a time; "Claims we can make"
python -m mule_sop.report_docs            # docs/REPORT.md, MODEL_CARD.md, CLAIMS.md from outputs

# Offline demo app
python -m mule_sop.app.prepare            # about 1 minute: demo bundle in outputs/app/
streamlit run src/mule_sop/app/main.py    # localhost only; "Demo mode" is the 9-step walkthrough
```

**Ollama is optional.** It is needed only for live STR drafting and `scripts/run_str_eval.sh` (local model `aml-student-typology2`; `OLLAMA_HOST` must be local). The app, the tests and the report docs run without it, using pre-generated drafts. The app hides "Generate live" when no local Ollama answers.

**Demo without any setup.** A fresh clone runs the app on the committed demo bundle in `demo_data/` (synthetic, about 1 MB, neutral account ids; 70 of the 315 simulated cases): `pip install -r requirements.txt` then `streamlit run src/mule_sop/app/main.py`. The app uses `outputs/` instead once `python -m mule_sop.app.prepare` has built a full bundle there; `python -m mule_sop.app.demo_data` rebuilds `demo_data/` from it.

**Hosting.** The server listens on localhost only (`.streamlit/config.toml`). To host the demo bundle, override at launch, never in the file: `STREAMLIT_SERVER_ADDRESS=0.0.0.0 streamlit run src/mule_sop/app/main.py`. On Streamlit Community Cloud, use `requirements.txt` (Python 3.12) with entry point `src/mule_sop/app/main.py`; Cloud manages the server address.

GPU work (the GNN notebook) runs on Google Colab; large data lives outside the repo ([docs/DATA.md](docs/DATA.md)). It builds on two earlier projects, imported and never modified: [`aml-pipeline`](https://github.com/coachuttam/aml-pipeline) and [`aml-gnn-transfer`](https://github.com/coachuttam/aml-gnn-transfer).

## Structure

```
configs/            policy/ (RBI values), simulator, tracing, workflow, sensitivity, STR
docs/               report, claims, model card, PRD, design, regulatory map, decisions
docs/diagrams/      Archify diagrams: JSON source, interactive HTML, PNG
docs/index.html     GitHub Pages site (with docs/architecture.html)
notebooks/          Colab GNN notebook
demo_data/          slim synthetic demo bundle the app falls back to (committed)
outputs/            saved evidence cited by the docs (small files tracked; the rest ignored)
scripts/            setup helpers and the STR evaluation runner
src/mule_sop/       detection, profile, tracing, workflow, reporting, simulator, app
tests/              pytest suite (unit, policy, security, smoke, report-doc checks)
```

## Licence

Copyright (c) 2026 Uttam Kumar. All rights reserved. Shared for viewing and evaluation only; see [LICENSE](LICENSE). Contact the author for any reuse.

## Disclaimer

Independent project; not affiliated with any vendor.
