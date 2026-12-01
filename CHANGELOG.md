# Changelog

## v1.0.1 (1 Dec 2026)

Live-demo readiness.

### Added
- **Committed demo bundle** `demo_data/` (about 1 MB, synthetic, every file at most 1 MB): a sample of 70 of the 315 simulated cases (every case with a draft, the demo cases and a sample of each outcome) with their requests, grievances and audit chain, 20 referral packages and STR drafts, and the evidence reports. Label-revealing account ids are replaced by neutral ids before writing. Built by `python -m mule_sop.app.demo_data`.
- **Fallback:** the app reads `outputs/` when it holds a complete bundle, else `demo_data/`, so a fresh clone runs every page and the 9 demo steps.
- **The 20 synthetic STR drafts** in `outputs/str/` are tracked (allowlist; checkpoints stay ignored). Drafts now load without checkpoints.
- **`requirements.txt`** for Streamlit Community Cloud or any host (app dependencies only).
- **README:** live demo and walkthrough placeholders, hosting notes.

### Changed
- **"Generate live" is hidden** when no local Ollama answers.
- **Server address:** still `localhost` in `.streamlit/config.toml`; hosting overrides it at launch with `STREAMLIT_SERVER_ADDRESS`, never in the file.
- **Package version** set to 1.0.1.
- **Repository renamed** to `rbi-debit-hold-sop`: clone URL and diagram source links updated (local folder and the `mule_sop` package unchanged).

### Verified
- **Fresh clone** (requirements.txt only, no LightGBM, aml-pipeline, Ollama or outputs/): every page and all 9 demo steps render headless from `demo_data/`; peak memory about 190 MB while rendering, about 90 MB for an idle server.

## v1.0.0 (1 Dec 2026)

First complete release. Synthetic data only; research prototype, not for production use.

### Added
- **Detection (A, B):** LightGBM behaviour model, profile check and logistic-regression fusion, evaluated on a simulated track and an IBM HI-Small track, with leakage probes.
- **Fund tracing and hold calculator (C):** proportional tracing, one hold line per account capped at the balance, merged holds across complaints, and a likely-innocent review flag; naive tracing as a baseline; LIFO as a config option.
- **SOP engine (D):** the clause 68 clocks of RBI/2026-27/311 (explanation, no-response referral, decision, day-31 rule), maker-checker approval, per-complaint hold lines, directions from listed authorities only, no automatic release. All regulatory values come from `configs/policy/india_rbi_2026.yaml`.
- **Customer notices (E):** at the hold, decision, direction and day-31 outcome.
- **Audit log (F):** hash-chained SQLite store and a 50(1A) record export (5-year retention).
- **Referral package and STR draft (G):** referral to the Jurisdictional Police Authority; hybrid STR drafts from a local LLM with every sentence checked against facts, and prompt-injection tests.
- **Grievances (H):** acknowledgement on receipt, resolution clock and a 68(9) MIS.
- **Mule lifecycle simulator** with police requests and genuine look-alike accounts.
- **90-day SOP simulation** with normal, stress and no-reminder runs, using common random numbers.
- **Sensitivity analysis** (one assumption at a time) with a pre-registered flag rule.
- **Offline Streamlit demo app** (localhost only) with a 9-step walkthrough.
- **Generated report docs:** `docs/REPORT.md`, `docs/MODEL_CARD.md` and `docs/CLAIMS.md`, every number cited to a saved output file.
- **Diagrams** (Archify): architecture, SOP state machine and police-request dataflow, every node cited to source; a GitHub Pages site in `docs/`.

### Evaluated and not adopted
- **GNN in fusion:** no measurable recall gain on fresh seeds 67-89; stays off (ADR-044, ADR-045).
