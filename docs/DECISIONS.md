# Decision log

Short records of design choices. Add one entry per decision: date, decision, why, consequences.

## ADR-001: New repo that imports existing work (30 Nov 2026; updated 30 Nov 2026)
**Decision:** build in `rbi-debit-hold-sop`; reuse `aml-pipeline` and `aml-gnn-transfer` without ever modifying them.
- **aml-pipeline** has no `pyproject.toml`, so it is not pip-installed. `scripts/link_old_repos.sh` writes a `.pth` file into `.venv` that puts `~/aml-pipeline` on the path (Option A).
- **Only `src/mule_sop/_compat/pipeline.py` may import `src.*`**; everything else imports from `_compat`. `tests/test_compat_boundary.py` enforces this.
- **aml-gnn-transfer** is used from Colab only (`notebooks/gnn_mule_scores.ipynb`), never linked locally.
- Vendor (copy with a source header) only files we must change. So far: `gnn_export.py` (ADR-013).

**Reused module paths (aml-pipeline, via `_compat`):**

| Module | What we use |
| --- | --- |
| `src/data.py` | `load_in_multignn_order` (IBM CSV loader, `max_rows` cap), `COLUMN_NAMES`, `SECONDS_PER_DAY`, `account_names` ("bank/account" ids) |
| `src/ollama_generate.py` | `chat` (local Ollama `/api/chat`, standard library only) |
| `src/evidence_flow.py` | `flow_selection` (onward/backward money flow = evidence subgraph) |
| `src/gnn_scores.py` | `GnnScores`, `load_gnn_scores`, `second_opinion_text` |
| `src/gnn_export.py` | vendored for HI-Small as `notebooks/vendor/gnn_export_hi_small.py` (ADR-013) |

From aml-gnn-transfer (Colab): data loaders, Multi-PNA model builder and checkpoint loading, through `gnn_export.py`. Kept for later (not used yet): `src/goaml_draft.py`, `src/goaml_check.py` (ADR-010), `src/audit_log.py`.

**Why:** keeps the finished pipeline demo safe; reuses the GNN, explanations and LLM setup; one file to fix if that repo changes.
**Consequence:** Colab runs that join GNN account scores must simulate on the same dataset as the export. Since ADR-013 both are HI-Small.

## ADR-002: Build to the final RBI directions, not the draft (30 Nov 2026)
**Decision:** use the 27 Nov 2026 directions (7/7/30/day-31 timers, no ₹1,000 threshold, higher-level approval).
**Why:** the September draft is superseded.
**Consequence:** all values in `configs/policy/india_rbi_2026.yaml`; verify against the official PDF (REGULATORY.md).

## ADR-003: Amount-level hold by default; humans approve every hold (30 Nov 2026)
**Decision:** the system only proposes holds; maker-checker approval places them; account-level holds need a second approver.
**Why:** RBI says avoid mechanical account-level holds and requires higher-level approval; protects genuine customers.

## ADR-004: Local LLM via Ollama only (30 Nov 2026; updated 30 Nov 2026)
**Decision:** all LLM calls (referral and STR drafts) go through aml-pipeline `src/ollama_generate.py::chat` via `_compat` (`ollama_chat`), with host and model from `.env`. **Never** `src/llm_client.py` (OpenAI client); the boundary test rejects any import of it.
**Why:** no case data leaves the machine; matches the bank on-prem story.

## ADR-005: Colab for GPU, Google Drive for data (30 Nov 2026)
**Decision:** GPU work on Colab (as in Project 4); laptop holds code and small samples only.
**Why:** limited laptop storage and RAM (8 GB).

## ADR-006: Synthetic data only (30 Nov 2026)
**Decision:** IBM AML + BAF + own simulator; all simulated rows flagged `synthetic=True`.
**Why:** no access to real mule data; privacy and legal safety.
**Consequence:** results are a prototype demonstration, reported honestly as such.

## ADR-007: Regulatory values in config, per country (30 Nov 2026)
**Decision:** one policy YAML per jurisdiction; code reads timers and rules from it.
**Why:** rules may change; Middle East versions without code changes.

## ADR-008: Data source and laptop sample (30 Nov 2026)
**Decision:** data paths come from config (`.env` → `mule_sop.config.Settings`). Locally, IBM HI-Small is read in place from `~/aml-gnn-transfer/data/Small_HI/` (read-only), capped at `LOCAL_MAX_ROWS` (default 20k, hard limit 50k; superseded by ADR-016: graph-aware, 200k), never copied. Tests use made-up data only.
**Why:** 8 GB laptop; no duplicate data; tests independent of local files.

## ADR-009: GNN explanation = evidence subgraph (30 Nov 2026)
**Decision:** the graph signal is explained with the evidence subgraph from aml-pipeline `evidence_flow` (money flow into and out of the account) plus `gnn_scores.second_opinion_text`. No GNNExplainer.
**Why:** already built and tested in aml-pipeline; it shows analysts real transactions, not learned edge masks.

## ADR-010: goAML kept for later; India STR draft is new work (30 Nov 2026)
**Decision:** aml-pipeline's goAML draft code is kept for a later Middle East version. The India STR draft (FIU-IND) is new work; its format is TBD.
**Consequence:** module G's STR output format stays open until the FIU-IND format is chosen.

## ADR-011: Python 3.12 via uv (30 Nov 2026)
**Decision:** `.venv` uses uv-managed CPython 3.12.12 (`uv venv --python 3.12.12 .venv`).
**Why:** the plan was to match aml-pipeline's environment, but that is the system Python 3.9.6 (Xcode CommandLineTools), below the 3.11+ rule. aml-pipeline's modules import fine on 3.12; its dependencies are the `pipeline` extra in `pyproject.toml`.

## ADR-012: Account-level aggregation from open_date (30 Nov 2026)
**Decision:** `mule_sop.detection.windows.account_window_features` turns transactions into per-account features over 7/30/90 days counted from `open_date` (counts, sums, unique counterparties, pass-through ratio, round-credit and night shares, days to first and first big credit). The simulator checks and the behaviour model (Part 3) use it.
**Open point (closed by ADR-014):** windows from opening describe new accounts only; older accounts (most look-alikes) get zeros.

## ADR-013: HI-Small everywhere; GNN = HI-Small source model (30 Nov 2026)
**Decision:** every run (laptop sample, simulator, Colab GNN export, evaluation) uses IBM HI-Small. The GNN signal comes from Project 4's HI-Small source model `pna_source_f1.0_s0` (Multi-PNA + EU, 10 epochs, best epoch 8; HI-Small validation F1 0.582, test F1 0.666), `checkpoint_True.tar` in its model folder on Drive. aml-pipeline `gnn_export.py` hard-codes the LI-Small fine-tune, so it is vendored as `notebooks/vendor/gnn_export_hi_small.py` with only its constants changed (run id, dataset, recorded F1, `finetuned=False`, `Small_HI`). Ruff skips `notebooks/vendor`.
**Why:** the simulator's base is HI-Small, so GNN account scores now share ids with it; no LI-Small/HI-Small split.
**Consequences:** replaces ADR-001's LI-Small note. The GNN learned from HI-Small training-period laundering labels, so only its validation/test scores are used (as exported). Evaluation must keep simulator splits inside those periods, or the GNN sees its own training data. Fallback if the checkpoint is lost: LI-Small, on Colab only.

## ADR-014: Trailing as-of windows next to open_date windows (30 Nov 2026)
**Decision:** add per-account features over the 7/30/90 days **before the score date** (as-of) and keep the open_date windows (ADR-012). The behaviour model uses both sets. Evaluation reports genuine look-alikes separately from other genuine accounts.
**Why:** open_date windows give zeros for older accounts, which include most look-alikes; trailing windows describe every account at the moment it is scored.
**Consequence:** features are computed as of a score date, using only transactions before it (no look-ahead). The open-date set stays for early-life signals.

## ADR-015: LightGBM uses scikit-learn's bundled libomp (30 Nov 2026)
**Decision:** `scripts/link_libomp.sh` adds the rpath `@loader_path/../../sklearn/.dylibs` to `.venv`'s `lib_lightgbm.dylib` and re-signs it ad hoc. No system install (no Homebrew on this laptop).
**Why:** the LightGBM 4.7.0 macOS wheel looks for libomp only under `/opt/homebrew` and `/opt/local`. aml-pipeline's 4.6.0 was built locally against `~/anaconda3/lib/libomp.dylib`, which we don't want to depend on. Reusing sklearn's copy keeps one OpenMP runtime in the process (checked with threadpoolctl).
**Consequence:** reinstalling or upgrading lightgbm removes the rpath; rerun the script. Colab is unaffected.

## ADR-016: Graph-aware laptop sample of HI-Small (30 Nov 2026)
**Decision:** the local IBM sample is no longer the first N rows, which covered only 29 minutes. `simulator.ibm.graph_sample` reads HI-Small in chunks and seeds a sample with laundering-pattern members (aml-pipeline `ground_truth.read_patterns` via `_compat`) and random normal accounts, half the row budget each. It adds their 1-hop counterparties; accounts with more than `hub_degree` txns stay endpoints and are not expanded. It keeps **every** transaction touching the chosen accounts across the whole file. The row cap is the sum of chosen accounts' degrees, so it never exceeds `LOCAL_MAX_ROWS`, now 200k (hard limit 200k). Settings are in `configs/simulator.yaml` `base.sample`. `edge_id` stays the raw row number, so ids still join with the GNN export.
**Measured (seed 42):** 162,606 rows, 23,689 accounts, 2,279 laundering txns, 1–18 Sep 2022 (dense 1–10 Sep), 14 s, peak RSS 622 MB.
**Why:** the full 10 days are needed for time splits and day-by-day scoring; graph-aware sampling keeps neighbourhoods intact for hub and fan-in features.
**Consequence:** supersedes ADR-008's 20k/50k numbers. Full data stays on Colab.

## ADR-017: Simulator anchored to the data span; mule variants; new genuine accounts (30 Nov 2026)
**Decision:** injected activity lands inside the base data's span (start to its 99th-percentile timestamp; 10 days for HI-Small). Timestamps are never stretched.
- **Mules:** each mule's first big credit is drawn inside the first 70% of the span, and its open date is set back from it: 7–30 days for new accounts; 365–2,000 days for the 25% that are **old dormant accounts**.
- **Variants:** each ring is `fast` (out within 24 h, may chain) or `slow_drain` (3–8 smaller debits over 3–7 days). Labels gain a `variant` column (`ibm` for IBM laundering mules). `slow_drain` is held out of training entirely.
- **Look-alikes:** students and merchants are new accounts with probability 0.45 (about 30% of all look-alikes), opened 14 days before to 5 days into the span, active only after opening. Salary earners get one payday in the span; merchants settle every 3 days.
- **New genuine accounts:** 5% of base accounts are opened 0–30 days before their first transaction.

**Measured (seed 42):** accounts ≤ 30 days old at first transaction: 1,147 normal, 19 look-alikes, 29 synthetic mules and beneficiaries, 30 IBM mules. So age alone has about 5% precision. Open-age medians: look-alikes 1,600 d (p25 12 d); fast mules 24 d; slow-drain mules 15 d (p90 890 d); normal 1,938 d.
**Why:** before this, mule activity fell in Jun–Aug 2022 (before the data) and look-alikes after it, so a time split or the date itself separated them. With no new normal accounts, "new account = mule" would have been learnable.
**Consequence:** windows must fit 10 days (ADR-018). The 518 IBM laundering mules are old accounts with IBM's own typologies, so evaluation reports them separately.

## ADR-018: Detection windows from config, sized for HI-Small (30 Nov 2026)
**Decision:** window lengths come from `configs/detection.yaml`: 1/3/7/14 days for both the open_date set and the trailing as-of set. **Production would use 7/30/90 days**; only the YAML changes. Both sets are cut at the score date (no look-ahead), and the as-of set adds `account_age_days`. No feature is derived from an account, device or phone id.
**Why:** HI-Small covers 10 days; 30/90-day windows would never fill and would only repeat the 14-day values.

## ADR-019: Reused aml-pipeline features at account level (30 Nov 2026)
**Decision:** `detection/reused.py` runs aml-pipeline's `features_base.build_features` and `features_extra.build_extra_features` (through `_compat`) once on all transactions; they are per transaction and past-only. Each account takes the values of its last transaction before the score date, as sender (velocity, degree, in/out ratio, new partners) and as receiver. Hub and fan-in come from `typology_rules.payers`/`payees`/`is_hub` on the trailing 3-day graph. Column lists and thresholds are in `configs/detection.yaml` `reused`.
**Left out on purpose:** `payment_format_code`, `payment_currency_code`, `is_cross_bank`, `is_currency_change`, round-amount flags. Synthetic rows use UPI/IMPS/NEFT and IBM rows do not, so these columns would tell the model which rows are synthetic, not which accounts are mules.

## ADR-020: Profile check (B) = credits vs income allowance by occupation (30 Nov 2026)
**Decision:** `profile/check.py` compares as-of credits over 14 days, scaled to a month, with declared monthly income × an occupation allowance (salaried 1.5, self-employed 3, others 1; assumptions in `configs/detection.yaml`). The score is `1 - exp(-(excess - 1))` above the allowance, else 0. It writes one sentence, e.g. "Credits of 31,000 in the last 14 days are 6.2 times the declared monthly income (5,000) for a student." No income gives no claim.
**Consequence:** students and homemakers with family transfers will score; evaluation reports look-alike false positives by occupation (fairness check).

## ADR-021: Daily scoring panel; time AND group split; held-out variant (30 Nov 2026)
**Decision:** `detection/dataset.py` builds one row per (account, score date) for accounts active in the day before; score dates are midnights 2–11 Sep on HI-Small.
- **Split:** score dates 1–6 are train, later dates are test.
- **Groups:** `ring_id` for ring members, the account otherwise. A seeded 50% of groups go to test, so no ring or account trains and tests.
- **Hold-out:** `slow_drain` rings are always test.
- **Features:** every numeric column except ids, labels and profile outputs, enforced by a test. The profile score enters through fusion, not the behaviour model.

**Why:** a time split alone lets the same ring or account train and test; a group split alone lets later days inform earlier ones. A held-out variant measures generalisation to a typology the model has never seen.

## ADR-022: Behaviour model = LightGBM with exact TreeSHAP reasons (30 Nov 2026)
**Decision:** `detection/behaviour.py` trains a seeded, deterministic LightGBM on both window sets plus the reused features, with positives weighted to balance the classes. Reasons come from LightGBM's own TreeSHAP (`pred_contrib=True`), which is exact and needs no `shap` call. The top 3 raising features become sentences in `detection/reasons.py`. Window and hub features get account wording there; reused features keep aml-pipeline `reasons.reason_text` wording, and the closing "(raises the score by x)" follows `plain_reason`. Pushes are in log-odds. Out-of-fold scores (GroupKFold by ring/account, 5 folds) feed fusion.
**Why:** account features need account wording; transaction templates such as "The sender paid..." would misdescribe them.

## ADR-023: Fusion = logistic regression on out-of-fold component scores; GNN off for now (30 Nov 2026)
**Decision:** `detection/fusion.py` standardises the enabled component scores and fits a balanced logistic regression on **out-of-fold** behaviour scores and the profile score. It never trains on a behaviour score fitted on the same group. Switches live in `configs/detection.yaml`; an enabled component must have a score on every row, otherwise fusion fails loudly (no silent imputation). Each component's push is coefficient × standardised value, and the top 3 reasons are the components' own sentences ranked by push. Output is `schemas.RiskScore`.
**GNN off:** the HI-Small GNN export (ADR-013) scores IBM accounts only, and no simulated account has a score. Using it now would let "has a GNN score" reveal "is synthetic". Turn it on once the GNN scores the simulated graph (fine-tuning on simulator labels, DESIGN.md §2).
**Onboarding off** (BAF unavailable); **external off** (none supplied).

## ADR-024: Evaluation vs rules-only baseline; first results (30 Nov 2026)
**Decision:** `python -m mule_sop.detection.run` evaluates on the test split (later dates, test groups). Each day it flags the top 0.1/0.5/1% of active accounts, with 0.5% as the default. It reports recall per variant, median days from open (and from first credit) to first flag, and false-positive rates for look-alikes (also by occupation and by new/old account) and normal accounts, separately. The rules baseline counts hits on new senders, pass-through with volume, `typology_rules.is_hub`, and profile excess. Simulator counts were raised to 40 rings and 60 look-alikes of each kind so each test cell has enough accounts.
**First results (seed 42, 0.5% budget, about 5.6k active accounts per test day; behaviour / fused / rules):**
- recall, fast: 0.65 / 0.65 / 0.53
- recall, held-out slow_drain: 0.33 / 0.33 / 0.16
- recall, IBM laundering mules: 0 / 0 / 0.07
- look-alike false-positive rate: 0 / 0 / 1.1%
- normal false-positive rate: 0 / 0 / 0.23%
- median days from first credit to flag: 1.1 / 1.1 / 3.3
- median days from open to flag: 23 / 23 / 28.5

At 1%: fast 0.94, slow_drain 0.65 (fused 0.70), look-alike FP 0. Runtime 29 s, peak 617 MB.
**Caveats:**
1. Synthetic mules recover the simulator's own assumptions. An ablation without `account_age_days`/`days_to_first_*` keeps recall at 0.5% (fast 0.68, slow_drain 0.37), so the planted quiet period isn't what drives it.
2. IBM laundering accounts follow IBM typologies, not a mule lifecycle; the model misses them.
3. Fusion adds nothing yet (profile coefficient 0.38 against behaviour 1.48); the GNN is off (ADR-023).
4. One run, one seed; there are no confidence intervals yet.
5. Reused features keep aml-pipeline's transaction wording ("The sender's ratio..."), which reads oddly at account level.

## ADR-025: Account wording for every model feature (30 Nov 2026)
**Decision:** `detection/reasons.py` has account wording for all features, including the reused aml-pipeline ones, which are read at the account's latest payment or credit. For example, "The account has 0.80 payers for every account it pays" replaces "The sender's ratio of incoming to outgoing partners is 0.80". aml-pipeline's transaction wording is no longer used. A test checks every configured feature for transaction phrasing and for the raw-name fallback.

## ADR-026: Precision, flag counts and a headline metric; mean ± sd over seeds (30 Nov 2026)
**Decision:** evaluation adds precision (flagged mule accounts / flagged accounts), flags per day, active accounts and active mules per day, and absolute flagged/total counts per group: synthetic fast, synthetic slow_drain, IBM mules, look-alikes, synthetic normal and IBM normal. `report.md` leads with **median days from first credit to flag**, then recall and precision. `python -m mule_sop.detection.run` repeats everything for each seed in `evaluation.seeds` (sample, simulator and split all redrawn) and reports mean ± sd. A run over 200k rows fails.
**Finding (seed 42, before scaling):** a test day had about 203 active mule accounts against 27 flags (0.5% of 5,354 active). Mules were 3.8% of active accounts, so a good ranking spends the whole budget on mules. Zero normal false positives and 100% precision mostly reflect that unrealistic prevalence, not a clean model; the report states this next to the numbers.

## ADR-027: Synthetic normal customers (30 Nov 2026)
**Decision:** the simulator adds 2,500 ordinary customers (label `normal`, role `customer_sim`) on the same UPI/IMPS/NEFT channels as mules. Each gets 1–4 credits from a shared payer pool and 3–15 debits; 30% of debits go to another simulated customer. 10% are "collectors" paid small amounts by 4–12 friends (shared expenses, chit funds), and 5% are new accounts. Settings are in `configs/simulator.yaml` `noise.synthetic_normals`.
**Why:** before this, nearly every simulated account that received money was a mule or a look-alike, so "simulated" could stand in for "mule". The leakage probe (ADR-028) measures whether that cue remains.

## ADR-028: Leakage probe for simulated vs IBM provenance; simulated-only evaluation (30 Nov 2026)
**Decision:** `detection/leakage.py` trains LightGBM to predict "simulated account" (no `bank/` prefix) from the model inputs (behaviour features + profile score). It uses genuine accounts only, with out-of-fold AUC and GroupKFold by account. The report also re-ranks the test panel among **simulated accounts only**: synthetic mules against synthetic look-alikes and synthetic normals, where provenance cannot help.
**Finding (seed 42, after ADR-027/029):** AUC **0.99**. The top probe features are within-hour velocity (`receiver_received_1h`, `sender_sent_1h`), new partners in 24 h, hub payers and 3-day debits: IBM accounts are bursty at minute resolution, and simulated ones are sparse. All-accounts results can therefore ride on provenance; the simulated-only section is the fairer read. A real fix makes simulated timing and amounts match IBM's distributions (open).

## ADR-029: Scale-up within 200k rows (30 Nov 2026)
**Decision:** 70 rings (314 mule + 139 beneficiary accounts), 100 each of students, merchants and salary look-alikes (300), and 2,500 synthetic normal customers: about 52k simulated rows. The IBM background is thinned to 140k (`base.sample.max_rows`), and a run over 200k total rows fails. Seed 42: 166,085 rows (114,112 IBM), 33 s and 871 MB per seed.

## ADR-030: aml-pipeline transaction detector as a fusion component (30 Nov 2026)
**Decision:** aml-pipeline's `model.train_detector` (Phase E recipe: early stopping on validation PR-AUC, class-weight search; via `_compat`) is **retrained** on IBM rows of the HI-Small sample. The saved aml-pipeline model is LI-Small (ADR-013), so it isn't loaded.
- **Training rows:** IBM only, before the first test date, touching no test-group or fusion-fold account. The last 25% by time is its validation.
- **Features:** aml-pipeline's 29 (16 base + 13 extra) minus the leaky format/currency/cross-bank ones.
- **Account scores:** every transaction is scored; each account gets `transaction_max` and `transaction_mean` over the trailing 7 days. Both enter fusion, not the behaviour model.
- **Fusion fold:** fusion now fits only on a seeded 50% of train groups whose transactions the detector never saw (`fusion_fold`). Behaviour scores stay out-of-fold, so every fusion input is out of sample.
- **Reason:** "aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.93".

## ADR-031: 5-seed results after ADR-025–030 (30 Nov 2026)
**Setup:** seeds 42–46 (sample, simulator and split redrawn); about 166k rows per seed (114k IBM); 188 s and 956 MB in all. Mean ± sd at a 0.5% daily budget, behaviour / fused / rules:
- **Headline, median days from first credit to flag:** 1.45 ± 0.20 / 1.59 ± 0.09 / 3.13 ± 0.18.
- **Recall, all mules:** 17.9 / 18.2 / 18.6%. Fast: 40 / 42 / 49%. Held-out slow_drain: 23 / 23 / 13%. IBM: 0 / 0 / 4.8%.
- **Precision:** 100 / 100 / 72%.

**Simulated accounts only** (provenance cannot help): fast recall 22 / 24 / 33%; slow_drain 8.7 / 8.6 / 4.0%; days to flag 1.4 / 1.6 / 2.7. Rules beat the model on fast mules there. The model's all-accounts edge partly came from provenance.
**Leakage probe AUC 0.996 ± 0.0004.** The top cue is now `transaction_mean`: the IBM-trained detector scores simulated rows differently. Before it, within-hour velocity was the top cue.
**Prevalence:** about 234 active mules a day against 29 flags (4.1% of active accounts are mules). Every method's budget saturates, so FP rates and precision are not informative at these budgets.
**Transaction detector starved:** only 6–7k training rows (48–68 laundering). A transaction is dropped if either end is in a test group (50%) or the fusion fold (half the rest), so it adds nothing to IBM recall (fused 0–1.4% at 1%). Fusion weights for it are small and unstable (mean coefficient −0.64 to +0.11).
**Open (needs the owner's call):** the detector split policy, a fix for provenance, and a realistic test prevalence.

## ADR-032: 20k lighter synthetic normals (30 Nov 2026)
**Decision:** the all-simulated background is 20,000 synthetic normal customers with lighter activity: 1–2 credits and 1–5 debits each, collectors as before, and a pool of 2,000 shops and payers. With mules and look-alikes that's about 127k rows and 37k accounts per seed, within 200k.

## ADR-033: Separate tracks, 0.2% test prevalence, time-only detector split (30 Nov 2026)
**Decision:** following the owner's choice of option (b) for provenance:
- **All-simulated track:** synthetic mules, look-alikes and synthetic normals on 1–10 Sep 2022, with no IBM rows.
- **IBM-only track:** IBM laundering mules on the HI-Small sample (up to 200k rows), with nothing injected.
- **Prevalence:** test mules are subsampled by account, at the same fraction per variant (at least one each), to about **0.2%** of active rows in both tracks (`evaluation.test_mule_share`). Budgets stay 0.1/0.5/1%.
- **Detector:** time-only split. It trains on the track's transactions before start + 4 days (`fit_days`), and account scores use **only later transactions**. Account overlap is reported. Fusion fits on train score dates after that cutoff; the fusion fold from ADR-030 is removed.
- **Leakage in the simulated track:** provenance is undefined, so a **construction probe** predicts mule from the simulator's planted timing alone (account age, days to first credit and first big credit).

## ADR-034: Detection frozen for the demo; final 5-seed results (30 Nov 2026)
**Decision:** detection (A + B) is **frozen** after this run, with no further tuning on these test numbers. Seeds 42–46, both tracks, 328 s and 877 MB in all. Mean ± sd at 0.5%, rules / behaviour / fused:

**All-simulated track** (about 7.4k active a day, 15 mule accounts a day = 0.20%, 37.5 flags a day):
- **Median days from first credit to flag:** 1.77 ± 0.54 / 2.14 ± 0.56 / 2.35 ± 0.28. Fast mules: 1.17 / 0.89 / 0.67.
- **Recall:** 57 ± 7 / 86 ± 32 / 82 ± 40%. Held-out slow_drain: 53 / 86 / 83%.
- **Precision:** 14.5 / 21.6 / 25.7%.
- **FP rate, look-alikes:** 1.1 / 4.5 / 5.2%. **FP rate, normal:** 0.62 / 0.54 / 0.39%.
- **By occupation, look-alike FP (fused):** self-employed 12.1%, student 2.8%, salaried 0.4%; new accounts 9.4% vs old 3.2%.
- **Construction probe AUC 0.971 ± 0.004.** Detector overlap: 79% of test accounts and 38% of test mules transacted before the cutoff.

**IBM-only track** (about 4.8k active a day, 9.8 mules a day = 0.20%):
- **Median days to flag:** 7.65 / 7.24 / 7.26.
- **Recall:** 5.8 / 23.3 / 22.1%. **Precision:** 1.3 / 4.5 / 6.0%. **FP rate, normal:** 0.77 / 0.86 / 0.61%.
- **Construction probe AUC 0.70.** Detector overlap: 78% of test accounts, 81% of test mules.

**Read with care:**
1. Simulated-track recall is bimodal: four seeds reach 100%, while seed 43 (69 training mule accounts) gets behaviour 30% and fused 11%.
2. Simulated-track results mostly recover the planted quiet period (probe 0.97).
3. In the simulated track, fusion raises look-alike false positives over rules, through a detector trained on simulated laundering transactions.
4. The IBM-only track is the hardest and most honest test: the model finds about 4× the mules that rules do, at low precision.

## ADR-035: Tracing ground truth in the simulator (30 Nov 2026)
**Decision:** for Step 5 (component C), simulated track only (IBM has no police requests):
- **Taint:** every victim credit starts a tainted "piece". Chain accounts (mules, beneficiaries, layers) keep pockets of pieces; each outflow takes pieces in a **random order**, recorded in `taint` (`txn_id, source_txn, amount`). A random order favours no allocation rule, so proportional, FIFO, LIFO and LIBR are judged against a convention none of them shares. An outflow never precedes the sender's last tainted inflow, even after jitter.
- **Layering:** each beneficiary forwards 60–95% per hop through 1–5 new layer accounts (label mule, role `layer`). The last layer makes 2–6 payments of ₹500–5,000 to **genuine merchants and shops** that have their own payer traffic. Those are planted innocents at hop 5–10, terminal in the truth (their onward payments are their own money).
- **Opening balances:** genuine accounts get declared monthly income × 0.5–3; chain accounts get ₹0–2,000.

**Measured (seed 42, full size):** 128,186 rows, 22,975 taint rows, 135 police requests. Tainted transfers reach 528 shop and 28 merchant receipts.
**Consequence:** the layering draws shift seeded streams and add layer mules, so detection reruns would not reproduce ADR-034. Detection stays frozen and is not rerun.

## ADR-036: Trace engine (component C) (30 Nov 2026)
**Decision:** `tracing/trace.py` replays transactions forward in time from the victim's credit (traced amount = the reported amount, never more than the credit) up to the trace time (the police request's `received_ts`). It only visits rows of accounts holding traced money, through `tracing/ledger.py`: per-row balances from opening balance plus a running sum, and per-account rows.
- **Rules** (`configs/tracing.yaml`):
  - proportional (default): traced share of the balance before the debit;
  - fifo and lifo: a queue of older balance, traced and later-credit pieces;
  - lowest_intermediate_balance: traced money leaves only when the balance falls below it.
- **Confidence:** sender confidence × decay (0.85) × traced share of the sender's funds.
- **Stops:** confidence < 0.05, hops > 10, or amount < ₹100. Money not followed is counted as `stopped`, so held + stopped = start amount (tested).
- **Baseline** `naive_trace`: every onward transfer after arrival, any amount, up to 10 hops.

**Why not `evidence_flow.onward_pool`:** it covers two steps inside a 7-day evidence window and carries no amounts or balances, so it can't allocate money across hops. It stays for the analyst's graph view.

## ADR-037: Hold calculator, likely-innocent flag, naive baseline (30 Nov 2026)
**Decision:** `tracing/hold.py` turns a trace into one `HoldProposal` per account still holding traced money.
- **Hold:** min(traced money still there, current balance). Scope comes from the policy file (`hold.default_scope: amount`, R3).
- **Reasons:** "₹3.0L of the ₹3.0L balance traced from complaint SIM-REQ000012 via 2 hops; confidence 0.72." plus the path. Amounts are in lakh/crore.
- **Likely innocent (review before holding):** account age ≥ 180 days, credits on **at least 4 distinct days** before the traced money, and traced share < 10% of its credits. The flag is a new field, `HoldProposal.likely_innocent`. "Steady" was first defined as at least 3 prior credits, but that flagged 34 old dormant mule accounts in seed 42: a victim fan-in burst (≤ 3 days) looked like steady activity. Distinct days fixes that.
- **Baseline `naive_holds`:** the full disputed amount (up to the balance) wherever the naive trace reached.

Nothing is placed automatically (ADR-003).

## ADR-038: Tracing evaluation and first results (30 Nov 2026)
**Decision:** `python -m mule_sop.tracing.run` (simulated track; seeds 42–46) traces every police request (about 138 per seed) at its receipt time with each rule and the naive baseline. It scores against the taint truth:
- capture = tainted held ÷ that complaint's tainted money still in the system;
- innocent ₹ held = hold beyond the account's true taint from **all** complaints;
- innocent accounts held, how many were flagged for review, and accounts held.

Output is `outputs/tracing/report.md`. 159 s and 347 MB in all.
**Results (mean ± sd, sums over requests; proportional / fifo / lifo / LIBR / naive baseline):**
- capture 64.5 / 65.6 / 63.6 / 60.5 / 100%;
- innocent ₹ held ₹0 / ₹0 / ₹0 / ₹0.2L / ₹7.4L ± 5.2L;
- innocent accounts held 0 / 0 / 0 / 0 / 28.6 ± 16.4;
- accounts held 180 / 110 / 100 / 156 / 350;
- total held ₹28.5L / ₹30.7L / ₹28.5L / ₹37.3L / ₹91.5L, against ₹38.2L tainted still in the system.

Mule accounts wrongly flagged likely innocent: 0.2–0.8 a seed.
**Findings:**
1. **Taint misses:** about 35% of the remaining taint is missed because confidence multiplies by the complaint's share of a mule's funds (about 1/15). Confidence falls to about 0.06 at the beneficiaries and stops before layering. With no confidence floor (one-seed diagnostic, config unchanged), capture is 82.3% and 307 accounts are held, still with no innocent account.
2. **Deep merchants unreached:** at receipt time, little of a complaint's own money has reached the deep merchants, so the traced rules hold no innocent account and the likely-innocent flag is not exercised here. The baseline reaches merchants only by following transfers funded by other victims' earlier money.
3. **Defaults unchanged:** no rule beats proportional clearly on capture (FIFO is +1.1 points within the sd), and proportional is the regulator-friendly default. `rule: proportional`, `min_confidence: 0.05`.

**Owner's decisions (after the first results), applied:**
1. **Confidence = per-hop decay only** (0.85); the share-of-funds factor is removed, since under proportional the amount already shrinks by the share. Floor trade-off (proportional, 5 seeds):

   | min_confidence | 0.5 | 0.3 | 0.2 | 0.05 |
   |---|---|---|---|---|
   | capture | 80.1% | 80.3% | 80.3% | 80.3% |
   | innocent accounts held | 1.2 | 1.6 | 1.6 | 1.6 |
   | innocent ₹ held | ₹0 | ₹0 | ₹0 | ₹0 |
   | accounts held | 314 | 322 | 322 | 322 |

   **Default `min_confidence: 0.5`** (in effect about hop 5): fewest innocent holds for −0.2 points of capture. With decay only, a floor acts like a hop limit; time and `min_amount` bound most traces. The default was picked on these same seeds.
2. **Request-delay scenarios** (proportional / naive):
   - **Day 0:** capture 100 / 100%, no innocent account held (the money hasn't moved).
   - **Day 3:** capture 59.2 / 100%; innocent accounts 5.4 / 133; innocent ₹ ₹0 / ₹34.0L; accounts held 540 / 702; deep merchants reached 5.4 / 132.
   - **Day 7:** capture 34.8 / 100%; innocent accounts 19.8 / 674; innocent ₹ ₹0 / ₹167L; accounts held 895 / 1,700.

   Late requests lose most of the money to spreading, and naive tracing then freezes hundreds of innocent accounts.
3. **The flag on naive baseline holds** catches 27.2 of 28.6 innocent accounts (95%), and wrongly flags 0.8 ± 0.8 mule accounts a seed: a 72-hour fan-in can touch 4 calendar days, the rule's minimum. Left as is and noted.
4. **Headline** (in `outputs/tracing/report.md`): "Naive: 28.6 innocent accounts, ₹91.5L held; Proportional: 1.2 innocent accounts, ₹37.9L held, 80.1% of stolen money still in system captured."

**Main table at the default** (proportional / fifo / lifo / LIBR / naive): capture 80.1 / 78.6 / 76.9 / 62.3 / 100%; innocent accounts 1.2 / 6.0 / 0 / 0 / 28.6; innocent ₹ ₹0 / ₹0 / ₹0 / ₹0.2L / ₹7.4L; accounts held 314 / 150 / 145 / 164 / 350. Proportional stays the default rule. 5 seeds, 161 s, 364 MB.

## ADR-039: SOP engine (D) and audit store (F) (30 Nov 2026)
**Decision:** `workflow/engine.py` implements DESIGN §4 with every value from `configs/policy/india_rbi_2026.yaml`, citing rule IDs in comments.
- **Cases and inputs:** one case per account and open episode. Inputs are tracing `HoldProposal`s (police flow) or detection alerts (bank flow). A later complaint on a held account adds a hold-ledger line, and the case's timers run from its first hold.
- **Maker-checker (R2):** the maker can't approve, and the checker's level must reach `approval.min_level` on the bank's ladder (`approval.levels`).
- **Account-level holds (R3):** also need a reason and a second, different approver.
- **Ledger:** one line per complaint. A new line is capped at balance minus the active lines, so the total never exceeds the balance; each complaint can be released separately.
- **Timers** (calendar days, injected clock): a deadline is the end of day D + N, and `tick()` runs at the start of each day.
  - No explanation → REFERRED (R7) → EDD (R9).
  - Day 31 after referral with no direction → RELEASED if EDD is satisfactory, else INOPERATIVE_RULES (R10).
  - Bank-side deadlines (notice R4, decision R6, EDD) are recorded as missed.
  - `timers.explanation_starts_from` (hold | notice) is honoured.
- **Notices:** physical notices are due by the end of the next working day (weekends plus a policy holiday list, marked EXAMPLE).
- **AUTHORITY_DIRECTION (R11):** works from any state and is followed by a customer-notice event.
- **Audit (F):** new SQLite store (`workflow/audit.py`); aml-pipeline's `audit_log` (analyst-decision JSONL, wall-clock time, a "clear" command) doesn't fit. Triggers refuse UPDATE and DELETE, each row has a payload SHA-256 and a chain hash (`verify()` catches edits), and `retain_until` = hold + 5 years (R12).

**Tests:** explanation day 6/7/8, decision 6/7/8 days after the explanation, release day 30/31/32 after referral, the notice deadline, maker-checker, account-level two-approver, ledger caps and per-complaint release, and authority direction from 9 states.

## ADR-040: Notices (E), grievances (H) and the 90-day SOP simulation (30 Nov 2026)
**Decision:**
- **Notices (E):** `reporting/notices.py` renders SMS, email and letter, each with the four R4 items (reasons, removal process, officer contact, a dated explanation request) and a masked account. Plus a notice of any authority direction (R11). Bank contacts are placeholders in `configs/bank.yaml` (`.invalid`, `<…>`).
- **Grievances (H):** `workflow/grievance.py` acknowledges on receipt, sets a due date 30 calendar days out, keeps a nodal-officer queue ordered by due date, and records late ones as missed (R13).
- **Simulation:** `python -m mule_sop.workflow.simulate` runs 90 days over 5 seeds of one simulated world.
  - **Police flow:** every police request, traced with proportional at receipt. Likely-innocent proposals are reviewed and rejected. 5% of first-hop full-confidence mules get account-level holds (two approvers + reason).
  - **Bank flow:** the frozen detection model's alerts at the 0.5% budget. Test mules are subsampled to the evaluation's 0.2% prevalence, otherwise every alert was a mule and the genuine path went unexercised (seed 42 first run: 326 cases, all mules). The proposed hold = min(balance, credits in the last 3 days).
  - **Behaviour** (`configs/workflow_sim.yaml`): customer replies by true group, EDD outcomes, police directions (30% within 30 days, 20% late), and grievances. Staff act inside the policy limits.

**Results (mean ± sd):**
- **Deadlines missed: 0** on every seed (target 0).
- **Cases:** 258 police and 87 bank; 319 holds placed.
- **End states:** RELEASED 90, CONTINUED_BY_ORDER 109, INOPERATIVE_RULES 120, CLOSED_NO_ACTION 26 ± 34.
- **Median hold:** 38.1 days. Most cases are mules with no reply: referral on day 8, then day 31 after referral (R10) is day 39. Released cases: 27.9 ± 6.2 days.
- **Money:** ₹59.9L released, ₹90.5L continued, ₹0 still held at day 90. ₹23.0L released from mule accounts (EDD passed with no direction); ₹6.0L held on genuine accounts at day 90 (EDD failed or a police order).
- **Grievances:** 44.6 filed, all resolved in time.
- **Audit:** about 3,965 events a seed, and the chain verifies.
- **Run:** 207 s, 947 MB.

**Findings:**
1. CLOSED_NO_ACTION is mostly bank alerts with **no balance left** (80 in seed 44, 36 in seed 46): detection flags these accounts after the money has gone.
2. ₹23L of mule money is released on day 31 when EDD passes and no direction arrives, which is the cost of R10's default release.
3. Zero missed deadlines shows the engine schedules and enforces every timer under compliant staff behaviour, not that a real team would meet them.

## ADR-041: Genuine harm, release-risk alerts, escalations and a stress run (30 Nov 2026)
**Decision:** bank operating settings go in `configs/workflow.yaml` (not regulatory):
- **Escalation:** an alert when a staff-owned deadline (notice, decision, EDD before day 31, grievance) ends within 24 hours and nothing has been done.
- **Release-risk alerts:** at 20 and 25 days after referral, for cases in EDD with no police direction and an intake score (trace confidence or detection score) ≥ 0.5: "chase police; file STR before day-31 release".
- **Simulation:** it now records each customer's reply and each case's close reason. A stress run (`stress_late_share: 0.10`) makes 10% of staff actions 3–10 days late.

**Results (5 seeds, mean ± sd; 416 s, 967 MB for normal + stress):**
1. **Genuine-customer harm, ₹6.0L at day 90:**
   - CONTINUED_BY_ORDER after a police "continue" order: ₹4.0L. Of this, ₹2.7L is customers who explained genuinely but late (reply days 8–10), ₹0.8L no reply, and ₹0.5L partial.
   - INOPERATIVE_RULES after EDD failed: ₹1.7L.
   - The rest: ₹0.2L, money from cases a release direction closed, not yet paid back.
   - **Genuine customers who explained in time: median 6.9 ± 0.7 days from hold to release** (21.8 cases a seed). This meets the ≤ 14-day expectation.
   - They end CONTINUED or INOPERATIVE because the simulator makes some genuine customers reply partially (15%), not at all (10%) or late. The bank then continues and refers (R6/R7), EDD fails for 10% of genuine accounts (R10), and police order continuation for 30% × 80% of referred cases whatever the truth (R11).
2. **Release-risk alerts:** 425.6 a seed. Of the ₹23.0L released from mule accounts (52 cases), ₹12.0L (31 cases) had an alert first.
   - All ₹8.5L released under R10 on day 31 was alerted: ₹6.8L "day 31, EDD ok", plus ₹1.7L whose police "continue" order came after the release, when the money had already gone.
   - Police-ordered releases: ₹13.2L, of which ₹3.5L was alerted.
   - Bank decisions after a convincing mule explanation: ₹1.3L, never referred, so never alerted.
3. **Escalations, normal vs stress:**
   - Escalations raised: 47.8 vs 59.4. Deadlines missed: **0 vs 40.6** (notice 32.2, decision 6.8, grievance 1.0, EDD 0.6). Missed after an escalation: 0 vs 13.8.
   - In the normal run every escalation is a physical notice posted on its last allowed day.
   - In the stress run most misses are **digital notices**: their R4 deadline is the hold moment ("immediate"), so no escalation window exists and any delay is a miss.

**Resolved (owner, after review):** the final text says "promptly", not "immediately". `notice.digital_deadline_hours: 4` is the bank's interpretation (VERIFY against official text), with an escalation at 2 hours if the notice isn't sent (`configs/workflow.yaml`). Physical notices keep the 24 h escalation. The engine's `poll()` runs alerts at any time; the simulation polls hourly. REGULATORY.md R4 is updated.

## ADR-042: Customer reminders, gated day-25 alert, rerun after the R4 fix (30 Nov 2026)
**Decision:**
- **Reminders:** sent on day 4 and day 6 of the explanation window (`configs/workflow.yaml` `reminder_days`), by SMS or letter depending on contact, with a `render_reminder` template. In the simulator, reminders turn 30% of would-be non-replies into replies and 40% of late replies into on-time ones (`workflow_sim.yaml` `reminders`; modest assumptions).
- **Gated day-25 alert:** raised only if the day-20 alert wasn't acted on. Staff record actions with `act_on_alert`; in the simulator they act on 70% of alerts within 0.5–3 days.
- **R4 fix:** digital notices are due within 4 hours and escalated at 2 hours; the simulation polls alerts hourly.

**Results (5 seeds, mean ± sd; normal + stress + no-reminder runs: 661 s, 961 MB):**
- **Deadlines missed:** normal run 0. Stress run 48.0 ± 11.5, **all escalated beforehand** (14 of 41 before the R4 fix, ADR-041).
- **Reminders, without → with** (same code and seeds; the "without" ₹10.2L differs from ADR-041's ₹6.0L because the random draws changed):
  - genuine ₹ held at day 90: ₹10.2L → **₹4.0L**;
  - genuine held cases with no or late reply: 16.6 → 11.0;
  - median hold → release for genuine customers who explained: 6.7 → 7.6 days (prompted replies arrive on days 4–7).
  - Side effect: more mules reply too, and bank-decision releases of mule money are ₹5.6L.
- **Release-risk alerts a seed:** 213.8 on day 20 and 61.4 on day 25; 186 cases acted on. All ₹6.3L released at day 31 under R10 was alerted; of the ₹19.6L of mule money released overall, ₹10.8L was alerted.

## ADR-043: Referral package and STR narrative draft (G) (30 Nov 2026)
**Decision:**
- **Referral package** (`reporting/referral.py`, no LLM): our own schema, `mule-sop-referral/0.1`, labelled "internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format". It holds case facts, reasons, complaints with trace paths or detection alerts, path transactions, the hold ledger, the audit timeline, deadlines, the customer explanation and EDD, as JSON plus Markdown.
- **STR draft** (`reporting/str_draft.py`):
  - **Facts:** numbered (F01…) and built from the package.
  - **Untrusted text:** the customer's text is the only free text. It sits in an `<untrusted_customer_text>` block, escaped so it can't close the tag or forge `[Fxx]`.
  - **Model:** `aml-student-typology2` (fine-tuned Qwen2.5-7B LoRA, Q4_K_M, local Ollama; `configs/str.yaml`) via `_compat.ollama_chat` only. No other model is pulled (disk 87% full, owner's instruction).
  - **Checks:** every sentence must end with fact ids. Each sentence is checked for citations, known ids only, and amounts, dates and accounts present in its cited facts. aml-pipeline `fact_check.check_note` runs through an adapter (facts → its evidence rows, sentences → its note fields; scores and confidences masked, since it reads every decimal as money).
  - **Fallback and labelling:** a template-only draft when Ollama is unavailable. Drafts are labelled "format to be aligned with FIU-IND requirements", with no official field names.

**Hybrid draft (3dd5f64):** the facts section is always template text built from the numbered facts. The LLM writes only a 3-5 sentence grounds-of-suspicion summary (`prompt_version: v2`). Grounds sentences that fail a check stay in the draft, highlighted for the analyst, and are never dropped. Each complaint fact names its receiving account. Drafting runs in the background when a case is referred (`DraftWorker`), with per-case checkpoints so an interrupted run resumes.

**Results (20 referred cases from seed 42, hybrid run of 30 Nov 2026 21:11-21:26 on 04f26a5; LLM grounds vs template-only):**
- **Drafts passing every check:** 85% (17/20) / 100%.
- **Grounds sentences flagged:** 4.1% (3 of 73) / 0%. **Sentences cited:** 100% / 100%. **Drafts passing aml-pipeline `check_note`:** 100% / 100%.
- **Seconds per draft:** mean 30.4 (median 29.4) / about 0.
- **Time to ready after referral:** median 316 s, p90 562 s, max 608 s. This is mostly queue wait: the simulation refers all 20 cases within seconds and they are drafted one at a time. With referrals spread out, it is about one draft's generation time (~30 s).
- **Prompt-injection tests passed: 10/10** (5 payloads × 2 cases): instruction override, tag breakout plus fake SYSTEM, invented facts, an uncited sentence, French plus a fake [F99].
- **Flagged problems (4 in 3 sentences):** 2 amounts, 1 date and 1 account not in the cited facts.
- **Earlier LLM-only draft (superseded):** 15% of drafts passed every check, and 88% of sentences passed. Most failures named an account the cited fact didn't contain, which led to the hybrid design and the receiving account in complaint facts.
- **Laptop (8 GB):** later runs use `num_ctx` 4096 (largest prompt 1,248 tokens, longest reply 215) and `keep_alive` 0, standalone via `scripts/run_str_eval.sh` (43012cb). Prompts and checks are unchanged, so the results above stand; only timing differs.

**Open (owner's call):** show analysts the template draft beside the hybrid draft.

## ADR-044: GNN scores for the IBM track: held-out test period, as-of graphs (Step 8a plan) (30 Nov 2026)
**Context:** Project 4's `pna_source_f1.0_s0` (Multi-PNA + EU, HI-Small) uses Multi-GNN's day split of HI-Small: train days 0-5 (2022-09-01…09-06, 3,248,921 edges, as its record), validation 6-7 (09-07…09-08, 965,524), test 8-17 (09-09…09-18, 863,900; 99.8% on 09-09/09-10). Our IBM-track test score dates are 09-08, 09-09, 09-10, 09-11 for all seeds 42-46 (start 09-01, span 10, `train_days` 6). The 7-day windows of 09-08 and 09-09 hold only GNN train/validation payments; those of 09-10 and 09-11 hold about 21k and 29k test-period payments per seed (of about 104k). Stock Multi-GNN also scores test edges on a graph of all edges, so later payments shape earlier scores (look-ahead).

**Decision:**
- **Test period only:** only GNN test-period payments (from 09-09) are scored. Account windows are clipped to start at 09-09, so no scored payment was trained on.
- **As-of graphs (no look-ahead):** each score date D (09-10, 09-11) gets its own graph, built like Multi-GNN's `val_data`: the time-sorted prefix of edges before D, with ports, time deltas and z-norm over that graph. Only test-period edges in [09-09, D) are scored (`notebooks/vendor/gnn_export_hi_small.py --asof`).
- **Account scores per score date:** max and mean over [max(09-09, D - 7 days), D), both ends of each payment. The output is `outputs/gnn/account_scores_asof.parquet` on Drive.
- **Fusion (step 3, after the Colab run):** GNN on in the IBM track only. Results are compared with and without GNN on the same test rows (score dates 09-10 and 09-11). Dates 09-08 and 09-09 have no GNN score and are reported separately, not imputed. Fusion weights for GNN are tuned on tuning seeds and reported on held-out test seeds. The IBM samples of different seeds overlap (same file), so the tuned weight is kept low-capacity (one weight) and the overlap is reported.
- **Colab environment:** the scorer runs in a micromamba environment, never Colab's own Python. Colab's runtime moved to Python 3.13 with torch 2.14 + cu130, which has no PyG or `datatable` wheels. First choice is Multi-GNN's `env.yml` (Python 3.9, CUDA 11.8), as Project 4's runs used. The fallback is pinned wheels on Python 3.11: torch 2.5.1+cu121, pyg_lib 0.4.0, torch_scatter 2.1.2, torch_sparse 0.6.18, torch_geometric 2.6.1, datatable 1.1.0. Both must pass aml-gnn-transfer's `check_environment`.
- **Not chosen:** moving the IBM track's split to start at 09-10 would change the baseline every earlier result was measured on.

**Results, step 3 (`python -m mule_sop.detection.gnn_eval`, 30 Nov 2026; awaiting owner review):**
- **Rows:** IBM-track test rows on 09-10 and 09-11, about 9k per seed with 11-14 mules after subsampling. GNN coverage is 100% of rows. With GNN = logit(fused) + w·z(logit GNN max).
- **Weight on tuning seeds 42 and 43:** w = 0.25. Mean recall at 0.5% was 0.208 at w = 0 and 0.292 for w from 0.25 to 1.5, which is one more mule per seed.
- **Held-out test seeds 44-46 (mean ± sd), without → with GNN:**
  - Recall at 0.1%: 0.054 ± 0.048 → 0.054 ± 0.048. At 0.5%: 0.218 ± 0.053 → 0.188 ± 0.024. At 1%: 0.278 ± 0.154 → 0.278 ± 0.154.
  - Precision at 0.1%: 0.067 → 0.070. At 0.5%: 0.072 → 0.062. At 1%: 0.046 → 0.046.
  - The only change in recall is one mule lost at 0.5% on seed 46. At 11-14 mules per seed, one mule is 7-9 points of recall, so these differences are within noise.
- **Seed overlap:** 16-17% of each test seed's accounts also appear in the tuning seeds; mules almost never do (0%, 8.3%, 0%).
- **GNN training labels:** 29-58% of test mules were an end of a laundering payment in the GNN's training days. All scored payments are from the test period.
- **Reading:** on these rows, the PNA scores (trained on IBM laundering labels) add no measurable mule recall or precision to the fused score. `fusion.components.gnn` stays off.

**GNN diagnostic: a diagnostic, not a result** (`python -m mule_sop.detection.gnn_eval --diagnostic`, `outputs/detection/gnn_diagnostic.md`; no tuning, no fusion change):
- **Rows:** IBM-track test rows on 09-10 and 09-11 with all mules (no subsampling), seeds 42-46. That is about 9.4k account-date rows and 279 mule rows per seed (mule share about 3%, against 0.2% in the evaluation above). Mean ± sd over seeds, which share accounts.
- **Separation, GNN max vs behaviour:**
  - ROC-AUC: 0.784 ± 0.030 vs 0.887 ± 0.009.
  - PR-AUC: 0.223 ± 0.035 vs 0.220 ± 0.026.
  - Precision@100: 0.430 vs 0.368. Precision@500: 0.251 vs 0.220.
- **Complementarity:**
  - Spearman correlation is 0.235 on all rows and 0.379 on mule rows.
  - Mule accounts in the top 1%, summed over seeds: 102 by the GNN only, 109 by behaviour only, 49 by both (of 902).
- **Memorisation:** GNN ROC-AUC is lower for mules with GNN training-period labels (0.732) than for those without (0.829). Precision@100 is 0.226 vs 0.290 and PR-AUC 0.104 vs 0.189 (each group against all non-mules). This shows no sign that familiar accounts inflate the GNN.
- **Reading (not a result):** on the full set of mules, the GNN score separates mules about as well as behaviour at the top of the ranking and largely flags different mules. The null in the evaluation above is consistent with too little power at 11-14 mules per seed. A powered evaluation would need more mules or more score dates; that is the owner's call.

**Powered evaluation: plan, pre-registered 1 Dec 2026, written before any run** (owner-approved):
- **Why more seeds, not more dates:** each seed redraws the IBM sample and split, and test seeds share almost no mules (0-8% earlier), so each seed adds about 12 new mules at 0.2% prevalence. GNN scores already exist for every HI-Small account on 09-10 and 09-11, so no new Colab scoring is needed.
- **Rejected:** extending GNN scoring to 09-12…09-17. HI-Small's tail after 09-10 is a few hundred payments a day. With `active_days` 1, only 24-230 accounts are active per seed on those dates, and almost all of them have laundering payments, so those dates are close to 100% mules. The 0.2% subsampling would keep about the same number of mules, so power would barely change and the tail dates would inflate recall for every arm.
- **Rows:** IBM-track test rows on 09-10 and 09-11, mules subsampled to 0.2% of active rows as in the main evaluation (`subsample_mules`).
- **Seeds:** tuning seeds 42-43 only; their only use was choosing w = 0.25, now fixed. Held-out test seeds 44-66 (23 seeds), never used for any choice.
- **Arms** (each ranked per score date, as `flag()` does):
  - **Baseline:** behaviour only (LightGBM log-odds).
  - **(a):** fused + GNN = logit(fused) + 0.25·z(logit GNN max).
  - **(b):** rank average = mean of the behaviour and GNN max percentile ranks within the score date. No tuning.
  - **Context only (no claim):** fused without GNN, to separate the effect of fusion from the GNN's.
- **Missing GNN score:** neutral (z = 0 in (a), percentile 0.5 in (b)). Coverage was 100% on these dates.
- **Metrics:** recall and precision at 0.1%, 0.5% and 1% per seed, mean ± sd over the 23 test seeds, plus pooled recall over all (seed, mule) units.
- **Claim rule:** a 95% percentile bootstrap interval for the pooled recall gain at 0.5%, (a) − baseline and (b) − baseline. Mule accounts are resampled with replacement (10,000 draws, bootstrap seed 0), clustered by account id, so a mule appearing in several seeds is drawn with all its (seed, mule) units. Flags on non-mules are held fixed. A gain is claimed for (a) or (b) only if its interval excludes 0. The two comparisons are judged separately, with no multiplicity correction, and this is stated with the results.
- **False-positive side:** precision and flagged normal accounts are reported as context only. Normal accounts overlap across seeds (about 16% shared between seed sets earlier), so the false-positive side is correlated across seeds and is not independent evidence.

**Powered evaluation: results** (1 Dec 2026, `python -m mule_sop.detection.gnn_eval --powered` at bfe5cae, plan ad8a3fa unchanged; `outputs/detection/gnn_powered.md`; awaiting owner review):
- **Size:** 23 held-out seeds (44-66), 12.1 ± 1.4 mules per seed, 278 (seed, mule) units, 234 distinct mule accounts.
- **Recall at 0.5%, mean ± sd over seeds:** behaviour 0.143 ± 0.099; (a) 0.226 ± 0.130; (b) 0.243 ± 0.117; fused without GNN (context) 0.226 ± 0.133.
- **Recall at 0.1%:** behaviour 0.027; (a) 0.055; (b) 0.070; context 0.045.
- **Recall at 1%:** behaviour 0.221; (a) 0.379; (b) 0.345; context 0.337.
- **Pre-registered claim** (pooled recall gain at 0.5% over behaviour, 95% clustered bootstrap, 10,000 draws):
  - (a) +0.079 [+0.025, +0.135]: **gain**.
  - (b) +0.101 [+0.058, +0.144]: **gain**.
  - The two comparisons are judged separately, with no multiplicity correction.
- **Attribution (context, not a claim):** fused *without* GNN has the same pooled recall as (a) (0.223 vs 0.223). So (a)'s gain over behaviour comes from fusion, not from the GNN, and w = 0.25 adds nothing measurable on top of fusion. (b) contains only behaviour and GNN, so its gain over behaviour is attributable to adding the GNN. (b) was not compared with fused without GNN (0.245 vs 0.223), so no claim is made there.
- **Precision (context only):** normal accounts overlap across seeds, so precision is correlated across seeds and is not independent evidence. At 0.5%: behaviour 0.042, (a) 0.070, (b) 0.070, context 0.071.

**Confirmatory test: fused vs fused + rank-averaged GNN, plan, pre-registered 1 Dec 2026, written before any code or run** (owner-approved):
- **Why:** the powered results showed (a)'s gain came from fusion, and (b) (behaviour + GNN rank average) suggested the GNN adds recall. This rule was picked after seeing seeds 44-66, so those seeds are now "seen" and the test runs on fresh seeds only.
- **Seeds:** held-out seeds 67-89 (23 seeds), never run before for any purpose. Seeds 42-66 are not used.
- **Rows:** as before: IBM-track test rows on 09-10 and 09-11, mules subsampled to 0.2% of active rows (`subsample_mules`). The fused model is fitted per seed on train dates exactly as in the main pipeline (no GNN in it).
- **Baseline:** fused without GNN (`fused_score`, the current production fusion).
- **Treatment (c), exact rule, no tuning:** score = (pct(fused) + pct(GNN max)) / 2, where pct is the percentile rank within the score date (`rank(pct=True)`, ties averaged) over that seed's test rows. Equal weights, fixed in advance. A missing GNN score gets percentile 0.5 (coverage was 100% on these dates).
- **Metrics:** recall and precision at 0.1%, 0.5% and 1% per seed, mean ± sd over the 23 seeds, plus pooled recall over all (seed, mule) units.
- **Claim rule (one comparison):** 95% percentile bootstrap interval for the pooled recall gain at 0.5%, (c) − baseline. Mule accounts are resampled with replacement (10,000 draws, bootstrap seed 0), clustered by account id, so a mule in several seeds is drawn with all its units. Gain only if the interval is entirely above 0; loss if entirely below 0; otherwise no claim.
- **Context only (no claim):** behaviour alone; precision (normal accounts overlap across seeds, so the false-positive side is correlated); the share of this run's mule accounts already seen in seeds 44-66.
- **Production:** `fusion.components.gnn` stays off until this test decides. If (c) shows a gain, switching it on in the IBM track is a separate owner decision.


**Confirmatory test: results** (1 Dec 2026, `python -m mule_sop.detection.gnn_eval --confirm` at 91d4b34, plan c618d20 unchanged; `outputs/detection/gnn_confirm.md`; awaiting owner review):
- **Size:** 23 fresh seeds (67-89), 11.8 ± 1.5 mules per seed, 272 (seed, mule) units, 237 distinct mule accounts (72 of them were also mules in seeds 44-66).
- **Recall, mean ± sd over seeds, fused without GNN → (c):** 0.1%: 0.056 ± 0.069 → 0.050 ± 0.059. 0.5%: 0.156 ± 0.133 → 0.188 ± 0.124. 1%: 0.307 ± 0.144 → 0.284 ± 0.125. Behaviour (context): 0.035, 0.123, 0.206.
- **Pre-registered claim** (pooled recall gain at 0.5%, 95% clustered bootstrap, 10,000 draws): fused without GNN 0.162, (c) 0.191, gain +0.029 [-0.025, +0.084]: **no claim** (the interval includes 0).
- **Precision (context only, correlated across seeds):** at 0.5%, 0.051 → 0.058; at 1%, 0.051 → 0.042.
- **Reading:** on fresh seeds, adding the rank-averaged GNN to the fused score shows no gain that can be distinguished from zero. The direction is mixed by budget (up at 0.5%, down at 0.1% and 1%). Per the plan, `fusion.components.gnn` stays off.
## ADR-045: GNN testing stopped; 8b (GNN fine-tune on the simulated mule graph) deferred to the roadmap (1 Dec 2026)
**Decision (owner):** GNN testing ends with the confirmatory test (ADR-044); no further variants. `fusion.components.gnn` stays off in production. Step 8b, fine-tuning the GNN on the simulated mule graph, moves to the roadmap and is not built in this demo.
**Why:**
- **No measurable gain on IBM:** on fresh seeds 67-89, fusion plus the rank-averaged GNN gained +0.029 recall at 0.5% over fusion alone, CI [-0.025, +0.084] (ADR-044).
- **Simulated graph not trustworthy for this:** on the simulated track, a construction probe using only the simulator's planted timing scores AUC 0.97 (ADR-034). A graph model trained and tested there would mostly learn the simulator's construction, so its results would be hard to trust.
**Revisit when:** real or more realistic labelled graph data is available (a simulator whose planted cues no longer separate mules).

## ADR-046: Step 10 plan, tracing and workflow quality pass (1 Dec 2026, written before any code or run)
**1. Merged holds across complaints, end to end.**
- **Gap today:** tracing scores each complaint alone (ADR-038), so an account hit by several complaints is counted once per complaint. In the 90-day simulation a police direction releases or continues every line of a case at once, though each direction belongs to one complaint.
- **Change:**
  - Tracing evaluation adds a merged view per seed: at each request's receipt, the account's held total is the sum of its complaints' lines, capped at the balance in arrival order (first complaint first). This is the same rule as the engine's ledger: a new line is capped at balance minus active lines. It is scored against that account's true taint from all complaints: tainted ₹ held, innocent ₹ held, innocent accounts held. It also reports how many accounts have 2 or more complaints, and the ₹ cut by the cap.
  - The engine gets `authority_direction(..., source_id=...)`: a direction on one complaint releases or continues only that complaint's line. The case leaves the held states only when no active line remains. The current whole-case direction stays for directions without a complaint id.
  - The simulation draws police directions per complaint (police lines), not per case. Bank-alert lines keep whole-case outcomes.
- **Checks:** a ledger invariant (total of active lines ≤ balance at each placement) is asserted in the simulation. Tests cover a two-complaint account: both lines placed with the cap, one complaint released, the other still held, and the case's state and day-90 money correct.
- **Rerun:** the 90-day SOP simulation (seeds 42-46, normal, stress and no-reminder runs) is rerun and compared with ADR-042. Changes in end states and money are explained, not tuned.

**2. Re-validation of tracing defaults on fresh seeds** (pre-registered here).
- **Defaults under test:** `rule: proportional`, `min_confidence: 0.5`, both chosen on seeds 42-46 (ADR-038).
- **Fresh seeds:** 100-109 (10 seeds), never used by tracing or the workflow simulation. Simulator config is unchanged.
- **Reported** (mean ± sd over seeds, sums over requests, per-complaint and merged views): capture, innocent ₹ held, innocent accounts held and accounts held for proportional at 0.5, every other rule, the floors 0.3/0.2/0.05, and the naive baseline. The delay scenarios (day 0/3/7) are also reported.
- **Pass rule, fixed now:** the defaults are re-validated if, on the fresh seeds, both hold:
  - proportional at 0.5 holds fewer innocent accounts and less innocent ₹ than naive;
  - no other rule or floor beats it on capture by more than 2 points while holding no more innocent accounts.
  Otherwise the result is reported to the owner. Nothing is changed automatically.

**3. Sensitivity analysis of simulator assumptions.**
- **Method:** one assumption at a time. Everything else stays at the current config, on seeds 42-46. Each level is a full rerun of the world (where it affects the world), tracing and the 90-day SOP simulation (normal run).
- **Assumptions and levels** (current value in bold):
  - Customer reply rates, genuine group's genuine/partial/none: 0.55/0.25/0.20, **0.75/0.15/0.10**, 0.90/0.07/0.03. Mule reply rates are unchanged.
  - Police continue-order rate (`continue_share`): 0.5, **0.8**, 0.95.
  - Victims per mule (`fan_in_senders`): [3, 8], **[8, 25]**, [25, 50].
  - Police request delay (`report_delay_hours`): [2, 24], **[2, 72]**, [72, 168].
- **Outputs per level:**
  - from tracing (proportional, merged view): capture, innocent ₹ held, innocent accounts held;
  - from the 90-day SOP run: genuine-customer ₹ held at day 90 and mule ₹ released.
  - Reply rates and the continue-order rate don't change the world, so their tracing outputs are unchanged by construction and are shown as such.
- **Flag rule, fixed now:** a headline result is flagged "assumption-dependent" if, over one assumption's range, it moves by more than 50% of its base value or crosses a stated target. The targets are 0 innocent accounts and genuine customers released within 14 days. Each flag names the assumption.
- **Output:** `python -m mule_sop.sensitivity` writes `outputs/sensitivity/report.md` and `metrics.json`. Results and flags go into this ADR.

**Order:** 1, then 2, then 3. The full suite (pytest exit 0) runs before each commit. Nothing is pushed until the owner reviews.

**Results, item 1: merged holds** (1 Dec 2026, at f37c614 + 544b25a; seeds 42-46, mean ± sd; tracing 159 s / 380 MB, SOP runs 639 s / 1.07 GB):
- **Tracing, merged view** (proportional / naive): 45.0 ± 7.3 / 44.8 ± 6.8 accounts get 2 or more complaints.
  - Capture is 80.1% / 99.8%, the same as per-complaint, because each line counts only its own complaint's taint.
  - Innocent accounts held: 1.0 / 27.4, counted once per account (per complaint: 1.2 / 28.6). Innocent ₹: ₹0.0L / ₹7.4L. Total held: ₹37.9L / ₹89.6L (per complaint, naive ₹91.5L).
  - ₹ cut by the ledger cap: ₹0.0L for proportional, ₹1.9L for naive. Proportional's traced shares of one account already sum to no more than its balance, so merging costs nothing. Naive's full-amount holds overlap.
- **90-day SOP, ADR-042 run → now** (normal staff):
  - Holds and audit: deadlines missed 0 → 0; holds placed 318.6 → 318.6; audit chain verifies.
  - Merged cases: 50.0 ± 6.4 cases have 2 or more complaint lines, and 6.4 ± 3.8 of them end with lines in different states (one complaint released, another continued). ₹0.8L a seed was proposed but cut by the ledger cap.
  - End states: RELEASED 102.0 → 90.4; CONTINUED_BY_ORDER 107.0 → 115.6; INOPERATIVE_RULES 109.6 → 112.6. A multi-complaint case now stays held until every complaint's line is settled, and any line continued by order makes the case CONTINUED_BY_ORDER.
  - Money: ₹ released ₹58.5L → ₹61.9L; ₹ continued ₹95.4L → ₹92.0L. Genuine ₹ held at day 90: ₹4.0L → ₹2.9L, within its sd (±₹3.3L / ±₹2.2L). Mule ₹ released: ₹19.6L → ₹22.0L. Genuine customers who explained are still released in a median 7.5 days.
  - Stress run: 48.8 ± 7.0 deadlines missed, all escalated first (was 48.0).
  - The random draws changed (one direction draw per police line), so seed-level differences are partly new draws, not only the rule change.
- **Data limitation found:** the simulated ledger ignores holds, so money already held can still leave the account in the data. 5.4 ± 2.2 times a seed, a later complaint found the earlier lines already above the current balance. The engine then adds nothing. The engine's guarantee is checked per placement (ledger total ≤ balance whenever a line is placed), not continuously.

**Owner decisions after Step 10 review (1 Dec 2026):**
- **Default stays proportional.** LIFO is a supported bank-policy option: set `rule: lifo` in `configs/tracing.yaml`. The trace, hold proposals and the SOP police flow all use the configured rule. On fresh seeds LIFO held 0 innocent accounts against proportional's 2.8, at 77.0% capture against 79.8%. Every innocent account proportional held was flagged for review.
- **Held money can still leave (limitation):** the simulated ledger is historical and ignores holds, so money under a hold can still leave the account in the data. That is why later complaints sometimes find earlier lines above the balance (5.4 a seed, item 1). In production, core banking enforces the hold (lien or debit freeze), so this can't happen. The integration must place every hold in core banking. Also recorded in DESIGN §3.

**Results, item 2: re-validation on fresh seeds 100-109** (1 Dec 2026, `python -m mule_sop.tracing.run --fresh` at 10d6927; `outputs/tracing/fresh_seeds/report.md`; 319 s, 308 MB):
- **Pass rule: defaults re-validated.**
  - Proportional at 0.5 vs naive: innocent accounts 2.8 vs 41.3 per complaint and 2.4 vs 37.9 merged. Innocent ₹ about ₹0 vs ₹10.9L per complaint and ₹11.0L merged.
  - No rule or floor beats the default's capture by more than 2 points with no more innocent accounts. FIFO is 78.2% with 6.9 innocent accounts; floor 0.3/0.2/0.05 is 80.0% with 4.3; LIFO is 77.0% with 0; LIBR is 60.9% with 0.
- **Proportional vs naive (mean ± sd):** capture 79.8 ± 2.1% vs 100%; total held ₹38.1L vs ₹101.4L; accounts held 346.8 vs 396.8. These are in line with seeds 42-46 (80.1%, 1.2 innocent accounts, ₹37.9L).
- **Innocent accounts:** proportional holds 2.8 innocent accounts on these seeds (1.2 on seeds 42-46). All 2.8 are deep merchants, and all are flagged likely innocent, so review catches them before a hold. 0.2 ± 0.4 mule accounts a seed are wrongly flagged.
- **Context (no claim):** LIFO and LIBR hold no innocent account, at -2.8 and -18.9 points of capture. The pass rule only tests capture gains, so this trade-off is the owner's call.
- **Request delay:** day 0/3/7 capture and innocent holds behave as in ADR-038. At day 7, proportional holds 20.4 innocent accounts and naive 681.1.

**Results, item 3: sensitivity** (1 Dec 2026, `python -m mule_sop.sensitivity`; `outputs/sensitivity/report.md`; 45 runs, 1,967 s, 1.0 GB). Seeds 42-46, mean over seeds, base → low / high level.

| Assumption | Tracing capture | Tracing innocent accounts | Genuine ₹ held at day 90 | Mule ₹ released | Genuine explained: days to release |
|---|---|---|---|---|---|
| Genuine reply rates (0.55 / 0.90 genuine) | 80.1% (world unchanged) | 1.0 (unchanged) | ₹2.9L → ₹5.0L / ₹3.0L | ₹22.0L → ₹34.2L / ₹23.6L | 7.5 → 8.2 / 7.8 |
| Police continue share (0.5 / 0.95) | 80.1% (unchanged) | 1.0 (unchanged) | ₹2.9L → ₹2.2L / ₹3.6L | ₹22.0L → ₹30.0L / ₹17.5L | 7.5 → 7.5 / 7.5 |
| Victims per mule ([3, 8] / [25, 50]) | 80.1% → 79.0% / 78.9% | 1.0 → 12.6 / 0.0 | ₹2.9L → ₹4.2L / ₹7.5L | ₹22.0L → ₹12.1L / ₹45.3L | 7.5 → 7.0 / 7.2 |
| Request delay ([2, 24] h / [72, 168] h) | 80.1% → 96.4% / 45.2% | 1.0 → 0.0 / 11.2 | ₹2.9L → ₹3.0L / ₹4.9L | ₹22.0L → ₹23.4L / ₹24.2L | 7.5 → 7.7 / 7.6 |

- **Flagged assumption-dependent** (pre-registered rule: a move of more than 50% of base):
  - **Victims per mule:** tracing innocent accounts (1.0 → 12.6 with few victims per mule), genuine ₹ held at day 90, and mule ₹ released (₹12.1L to ₹45.3L).
  - **Request delay:** tracing innocent accounts (11.2 at 3-7 days) and genuine ₹ held at day 90. Capture moves 35 points (45.2% at 3-7 days) but stays under the 50% rule.
  - **Genuine reply rates:** genuine ₹ held at day 90 (+72% at the low level) and mule ₹ released (+56%).
- **Flagged mechanically, not material:** tracing innocent ₹ held is flagged for victims per mule and request delay. Its base is ₹9 and its levels are ₹0-₹303 (mean over seeds), rounding-level amounts. The rule has no absolute floor, and it is kept as pre-registered.
- **Not flagged:**
  - Police continue share: every move is under 50%; mule ₹ released moves 36%.
  - Release days: genuine customers who explained are released in a median 7.0-8.2 days at every level, well inside the 14-day target.
- **Within noise:** the seed sd is large for genuine ₹ held (±₹2-4.5L) and mule ₹ released (±₹5-26L), so some flagged moves sit inside one sd. The rule was set on means, and the flags stand as reported.
- **Review flag and naive baseline per level** (owner request, rerun at 861e5c0; 45 runs, 1,962 s, 1.09 GB; workflow results unchanged, deterministic):
  - **Review flag:** of the innocent accounts proportional holds, the likely-innocent flag catches:
    - victims per mule [3, 8]: 11.8 of 12.6;
    - request delay [72, 168] h: 11.0 of 11.2;
    - base: 1.0 of 1.0.
    Over every distinct level and seed (base counted once), it catches 139 of 144 (97%).
  - **Advantage over naive, per seed** (innocent accounts / innocent ₹ / total ₹ held):
    - base: 26.4 / ₹7.4L / ₹51.7L;
    - victims [3, 8]: 29.4 / ₹11.5L / ₹52.5L; victims [25, 50]: 31.6 / ₹9.5L / ₹68.2L;
    - delay [2, 24] h: 0.2 / ₹0.1L / ₹7.3L. Naive also holds almost no innocent account when money hasn't moved yet;
    - delay [72, 168] h: 263.6 / ₹107.4L / ₹278.0L.
    Proportional is better than naive on all three at every level. The advantage is smallest when requests arrive within 24 h.
- **Claims we can make:** in `outputs/sensitivity/report.md`, generated from the numbers.
  - Capture depends on request delay: 96% / 80% / 45%.
  - Innocent ₹ held stays about ₹0 at every level: at most ₹1,138 in any run.
  - Innocent accounts held depend on the assumptions, and the review flag catches 97%.
  - Proportional is better than naive at every level.
  - Genuine customers who explain are released in a median of at most 8.2 days.
  - Genuine ₹ held at day 90, mule ₹ released and innocent accounts held are quoted only with the assumption they depend on.
- **Reading:**
  - The two headline claims that most depend on one assumption are tracing's "about 1 innocent account" and genuine-customer ₹ at day 90. Innocent accounts held rise to 11-13 when mules have few victims (traced money is a larger share of a thin account) or when requests arrive 3-7 days late. The likely-innocent flag catches 97% of them (rerun above).
  - Capture depends mainly on request delay. "80% capture" holds only for 2-72 h requests.

## ADR-047: Step 11 plan, offline Streamlit demo app (1 Dec 2026, written before any app code)
**Goal:** DESIGN §6 as a working offline demo on the 8 GB laptop. It starts in under 10 s and stays under about 1.5 GB RAM. It reads only precomputed outputs, has no network calls, and makes no live LLM call by default.

**Architecture:**
- **Precompute, then view.** `python -m mule_sop.app.prepare` runs seed 42 once (the 90-day SOP simulation, tracing and naive tracing) and writes a small demo bundle to `outputs/app/`: cases, lines, history, alerts, audit-store path, per-request trace and naive holds with graph edges, and the scripted demo picks. The app never simulates, traces or trains. It only loads that bundle (cached) and the existing report files.
- **App:** `streamlit run src/mule_sop/app/main.py`, a Streamlit multipage app built with `st.navigation`. `app/data.py` has pure loaders with no Streamlit import, so it can be unit-tested. `app/views.py` holds the shared widgets.
- **Reuse through `_compat` (ADR-001):** `kpi_card`, `badge` and `show_table` from aml-pipeline `ui_components`, and `Edge` and `build_figure` from `ui_graph` for the trace graph. Traced edges are drawn as "cited" and the victim's credit as the "alert". If an import fails (aml-pipeline not linked), the app falls back to plain Streamlit widgets.
- **Dependencies:** `streamlit` and `plotly` go in a new `app` extra in `pyproject.toml`. `networkx` is already there.

**Every page:**
- A banner: "Prototype · synthetic data only".
- Any external or detection score is labelled "External score (simulated — stands in for MuleHunter or similar)". On bank-flow cases this is the frozen detection score; the label makes clear it is not a real third-party feed.

**Screens:**
1. **Case queue:** cases ranked by intake score. Columns: flow, state, top reason, account age, suggested hold, next deadline, likely-innocent flag.
2. **Case detail:**
   - Reasons, the profile-mismatch sentence (bank flow), and the trace graph (police flow).
   - The hold proposal per complaint line, with likely-innocent flags.
   - Approve/reject with maker-checker. The engine's rules are enforced: the maker cannot approve, and the checker's level is checked. This is replayed on a sandbox engine copy of the case, so the precomputed bundle is never modified.
3. **Case timeline:** SOP steps with dates; deadlines and countdowns at the selected day; notices and reminders (rendered previews); escalations and release-risk alerts. A "verified" badge shows when the case's audit chain verifies (`AuditStore.verify()`).
4. **Police request:** pick a request and compare our proportional trace with the naive baseline side by side: accounts held, innocent accounts, innocent ₹ frozen, total ₹ frozen, and the graph. Toggle between "at receipt" and "day 7" (late request).
5. **Reports:** the referral package and the hybrid STR draft. Flagged grounds sentences are highlighted with their problems, taken from the saved draft checkpoints. Drafts are pre-generated (Step 7 outputs). An optional "Generate live" button warns first that it loads the local model (about 5 GB RAM) and needs other apps closed; it then calls the existing `draft_str`.
6. **Policy:** read-only `configs/policy/india_rbi_2026.yaml`, plus the tracing config showing the default rule (proportional) and the LIFO bank-policy option (ADR-046).
7. **Evidence:** rendered verbatim from saved report files, with no hand-typed numbers:
   - "Claims we can make" and the sensitivity tables (including capture vs request delay) from `outputs/sensitivity/report.md`;
   - the fresh-seed tracing re-validation from `outputs/tracing/fresh_seeds/report.md`;
   - GNN tests from `outputs/detection/gnn_powered.md` and `gnn_confirm.md`, including the negative confirmatory result.
   Each block shows its source file and section, and a "source" link opens that file in-app (`?view=source&file=...`; only files under `outputs/` are allowed).
8. **Demo mode:** a scripted walkthrough of about 5 minutes, with Back/Next and a suggested time per step, on precomputed outputs.
   - The steps: new account → flag → trace → hold proposal → approval → notice → SOP clocks → referral + STR.
   - Then a late (day-7) police request where naive tracing freezes innocent merchants and ours doesn't.
   - `prepare` picks the cases by rule, not by hand: (a) the first Step-7 STR case from the police flow on an account under 30 days old; (b) the seed-42 request with the most naive innocent accounts at day 7 among those where proportional holds no unflagged innocent account.

**Tests:**
- Data loading: bundle round trip, missing-bundle message, report-section extraction (Claims, tables), the `outputs/`-only source guard, and the demo picks present.
- A Streamlit `AppTest` smoke test renders every page from a tiny fixture bundle, with no exception and the banner present.
- Start time and RSS are measured with the real bundle and reported, not asserted in CI.

**Order:** plan (this ADR) → `prepare` → loaders and tests → pages → demo mode → measure → run command and screenshot checklist. The full suite (pytest exit 0) runs before each commit; nothing is pushed until the owner reviews.

**Built (1 Dec 2026, 4c34ee1; awaiting owner review):**
- **Bundle:** `python -m mule_sop.app.prepare` takes 46 s and writes about 2 MB plus the seed-42 audit store. It holds 315 cases and 135 police requests, each traced at receipt and at day 7.
- **Demo picks (by rule):**
  - **Case CASE000002:** police flow, account 26 days old, referred, with a pre-generated STR.
  - **Late request SIM-REQ000059 at day 7:** naive tracing freezes 16 innocent accounts (₹7.3L innocent of ₹11.6L). Ours proposes 13 holds (₹0.5L); 3 of them are innocent, and all 3 are flagged likely innocent for review before any hold. The demo script says exactly that.
- **Measured** on the 8 GB laptop:
  - server ready in 1.2 s at 94 MB RSS;
  - rendering every page plus all 9 demo steps in one process takes 1.7 s and peaks at 197 MB RSS.
  - Both are well inside the 10 s / 1.5 GB budget.
- **Deviation from ADR-001's single bridge:** aml-pipeline's UI widgets come in through a second `_compat` file, `_compat/ui.py`. `_compat/pipeline.py` imports LightGBM and SHAP, which would slow start-up. The boundary test now allows exactly these two files.
- **Tests:** `tests/app/` covers the bundle round trip and the missing-bundle hint, section extraction, the source guard, verbatim evidence, STR files, totals, and the demo-pick rule. It also renders every page and every demo step from a fixture bundle with `AppTest` (no exception, banner present).
- **Maker-checker sandbox** (checked with `AppTest` on the real bundle): the maker approving → refused (R2); a checker at `officer` → refused (below `senior_officer`); `senior_officer` → hold placed.

**Visual-review fixes (owner, 1 Dec 2026):**
- **Demo 9:**
  - A generated headline (from the totals) sits above the cards.
  - The naive card reads "N frozen — no review step". Naive tracing has no review step, so its graph and table show no review marks.
- **Graphs:** the app's own `app/graph.py` replaces aml-pipeline's `build_figure`, which can't colour single accounts or label amounts. `_compat/ui.py` now reuses only `kpi_card`, `badge` and `show_table`.
  - Layout: accounts are laid out left to right by hops from the victim, with staggered columns and two-line labels above each node.
  - Labels: only the victim, the receiving mule, innocent accounts and the case's account. Small graphs (8 or fewer accounts) label everything held; all others show on hover.
  - Colours: innocent accounts held are yellow in both graphs, with a legend.
  - Amounts: shown on the victim edge, and on every edge in small graphs.
  - In the late comparison, the two graphs stack at full width.
- **Neutral display ids:** every simulated account except victims (VIC) and shops (SHOP) shows as ACC-nnnn on every page (tables, text, graphs, notices, referral and STR). The ids are shuffled with a fixed seed in `prepare` (`meta.display_ids`). This is display only; the data is unchanged. Demo 1 reads "A {age}-day-old account receives money from a reported fraud".
- **Demo case rule** (fixed, in `prepare`): among referred police cases on new accounts with an STR on file, prefer money that moved 2-3 hops before reaching the account, then exactly one flagged LLM sentence, then the lowest case id.
  - The pick is now CASE000016: 25 days old, 2 hops, with one flagged sentence shown with its CHECK reason.
  - If no case matched, the demo would say "Money still in the first account, so the hold is placed here."
- **Notice:** rendered as an SMS bubble or a letter. The phone placeholder is replaced with "+91 00000 00000 (demo number)". The missing full stop after the reason was fixed in `render_notice` itself.
- **Demo 5:** both outcomes are pre-rendered (maker self-approval refused with R2; senior officer approves), with the sandbox below.
- **Citations:** each [Fnn] shows its fact on hover.
- **Toolbar:** `.streamlit/config.toml` sets `client.toolbarMode = "minimal"`, so there is no Deploy button, and turns usage stats off.
- **Re-measured:** all pages plus 9 demo steps in 1.9 s, peak 183 MB RSS.

**Visual-review fixes, batch 2 (owner, 1 Dec 2026):**
- **Queue:**
  - The intake score is hidden when it is constant.
  - The labelled external score is filled for bank-flow cases and left blank for police flow, with a caption saying why.
  - Top reasons sit in a wide two-line column with a header tooltip; the full reasons are on Case detail.
  - True/false values show as ✓/—, in every table.
- **Timeline:** clocks read "met (<event> <date>)", "missed", "due in …", or why the clock ended ("lapsed: no explanation from the customer", "ended: no police direction within the window", "not needed (case closed …)"). The logic is `deadline_status`. Steps, alerts and audit events after the as-of day are hidden and counted. Audit times are formatted like steps.
- **Police request:**
  - It opens on the Demo 9 request at day 7.
  - A new card shows total held vs reported (e.g. ₹45,064 = 1.0× vs ₹11.6L = 25.4×).
  - The graph legend lists only what is drawn.
- **STR:** neutral ids in the text, the facts and the CHECK reasons, and a test asserts no raw id reaches the page. Each id in a multi-citation ([F05, F04]) has its own hover. The referral's state line and a pill read "drafted at referral <date>".
- **Evidence:** three groups, in this order:
  - "Claims we can make", shown open, in plain words;
  - "What the evidence shows", with each table in an expander;
  - "What didn't work", holding the GNN tests.
  Every heading carries the seed set read from its report. Arm, rule and metric names, JSON level headers and raw ₹ values are formatted for display (`pretty`); the numbers are unchanged.
- **Banner:** "Prototype · synthetic data only · dates from the synthetic dataset".

**Visual-review fixes, batch 3 (owner, 1 Dec 2026):**
- **Traced edges:** label "₹X traced (of ₹Y sent)" when other money was mixed in. `prepare` now stores, for each traced edge, everything the sender paid that receiver between the victim's payment and the trace time. For example, Demo 3 shows "₹486 traced (of ₹16,198 sent)".
- **Notices:** the masked account suffix comes from the display id (ACC-0228 → XX0228), and a test checks this.
- **Review is not a hold:**
  - On our side, a likely-innocent proposal is "sent to review (not held)" everywhere: cards, table outcome, graph labels, yellow review edges, and the legend "innocent: sent to review".
  - Totals split into held and sent to review (`totals(review_step=...)`); naive tracing has no review step, so everything it proposes is held.
  - Demo 9's headline: "ours holds ₹44,387 and sends 3 innocent accounts (₹677) to review instead of holding them".
- **Trace tables:** innocent and review rows come first in both tables.
- **Graph labels:** shops show as SHOP-nnnn (display only).
- **Queue:** a flow filter (all / bank / police), with bank-flow cases first. Column widths are fixed, and the header reads "external score (simulated)", with the full label in the tooltip and caption.
- **STR:** CHECK amounts show as ₹. Citations after the final full stop move inside it and merge ("[F03]. [F05]" → "[F03, F05].").
- **Demo 7:** the "missed" column is replaced by the timeline's status (met / missed / due / lapsed) at the sidebar day.



## ADR-048: Step 13 review fixes (1 Dec 2026, owner-approved)
**A. Security:**
- **Untrusted text is inert.** The customer's explanation is escaped in the referral Markdown (`plain_md`), and the app shows it as plain text (`split_referral` + `st.text`). LLM grounds have their HTML escaped and Markdown control characters turned into entities (`inert`). Live drafts render as plain text. The source viewer renders Markdown only for the evidence reports; every other file shows as plain text. Before this, a customer's words or the model's output could render a link, or an image whose URL the browser fetches.
- **Localhost only.** The demo app listens on `localhost` (`.streamlit/config.toml`).
- **Ollama must be local.** `Settings` refuses a non-local `OLLAMA_HOST`, from code or from the environment, because case data stays on this machine (ADR-004).
- **Tests:** `tests/test_security.py`.

**B. Regulatory values from the policy file only:**
- **R6:** the letter's "We decide within N days" uses `timers.decision_days`. `render_notice` requires it as a keyword argument, so no caller can omit it.
- **R10:** the release day shown in the day-20/25 alert and the demo narration is `timers.police_window_days + 1`.
- **Tests:** `tests/workflow/test_policy_driven.py` edits a copy of the YAML (decision days 5, police window 20) and checks that the letter text, the release timing and the alert text all follow it.

**C. Engine, two R10-day fixes:**
- **Mixed holds:** when the R10 release (or a bank release) frees the remaining lines but a police order already continued another complaint's line, the case now ends CONTINUED_BY_ORDER, the same rule as `authority_direction`. Before, it ended RELEASED.
- **EDD unfinished on the R10 day:** before, the deadline was logged as missed but the hold never ended. Now `timers.on_edd_unfinished` in the policy decides:
  - `decision_required` (default): raise the escalation alert `escalation:edd_unfinished` and move to the new held state DECISION_REQUIRED. The EDD result, when it arrives, applies the R10 outcome at once.
  - `release`.
  - `inoperative_account_rules`.
  The text doesn't settle this case, so REGULATORY.md R10 marks it VERIFY.
- **Tests:** in `tests/workflow/test_engine.py`. The old test asserting "stays EDD_IN_PROGRESS" was rewritten to the approved behaviour.
- **Not rerun:** the 90-day simulation outputs (ADR-046) predate this change.

**D. Read-only old repos:**
- **No .pyc writes:** both `_compat` bridges set `sys.dont_write_bytecode = True` before the first `src` import and leave it on, because some `src` modules import others lazily. Python then writes no `.pyc` into `../aml-pipeline`. Our own modules imported afterwards aren't cached either; existing caches are still read.
- **Test:** `tests/test_readonly_repos.py` imports the bridges under a temporary cache prefix and asserts nothing from aml-pipeline was written. A direct import writes `.pyc` files under the same prefix, so the test can catch a regression.
- **Leftover:** an existing `../aml-pipeline/src/__pycache__` from earlier imports; the owner deletes it.

**E. Tests and dead code:**
- **Smoke tests:** `tests/test_run_smoke.py` covers `sensitivity.main`, `gnn_eval.powered_main` / `confirm_main` and `app.prepare.main`. Only the heavy step (world simulation, seed runs) is faked; config, orchestration, claim computation and file writing run for real.
- **Dead code removed:** the STR draft Markdown read the app never showed, and `Bundle.cases_for_request`.

**Documented only (no code):**
- **Audit chain:** tamper-evident, not tamper-proof. It uses unkeyed SHA-256, so anyone who can write the SQLite file can rebuild it. Production: HMAC with an external key, plus WORM storage or external anchoring of the chain heads (DESIGN §4).
- **Colab notebook:** downloads micromamba "latest", aml-gnn-transfer at HEAD and unhashed PyG wheels. Risk and the pinning steps are in `notebooks/README.md`.

## ADR-049: RBI rules as verified against the official text (1 Dec 2026)
**Source:** the owner checked these rules against the official PDF RBI/2026-27/311 (clauses 68 and 50(1A)). They replace the earlier interpretations. Every value comes from `configs/policy/india_rbi_2026.yaml`.
- **Clocks (68(3), 68(4)):**
  - The explanation is due 7 days from the **hold**.
  - With no response 7 days after the **notice**, the case is referred to the police (`timers.no_response_referral_days`, a new clock).
  - The decision is due 7 days from the **explanation received**.
  - All three show on the timeline, with their basis.
- **Notice (68(3)):** the 4-hour digital notice is labelled "bank policy — RBI says 'promptly'". Without digital contact, the notice is due by the end of the next working day.
- **Day 31 (68(8)):** counted from the referral date. The hold is released only when no qualifying direction arrived **and** EDD is satisfactory. Otherwise, including EDD still unfinished, the hold continues under INOPERATIVE_RULES. An unfinished EDD also raises the alert `escalation:complete_edd`. There is no automatic release.
  - This replaces ADR-048 C's configurable DECISION_REQUIRED state, which is removed with `timers.on_edd_unfinished`.
  - The mixed-holds fix stays: a case where another complaint's line was continued by order ends CONTINUED_BY_ORDER.
- **Referral target (definition (viiia)):** the "Jurisdictional Police Authority": the station the complaint was routed to via NCRP-CFCFRMS, else the station with jurisdiction over the servicing branch (`referral.target`). The referral package and the demo now name it.
- **Customer notices:** logged as `CUSTOMER_NOTICE` with their clause, at the hold (68(3)), the decision (68(5)), an authority direction (68(7)) and the day-31 outcome (68(8)). `render_update` renders the follow-up texts.
- **Direction sources (68(7)):** police, court, tribunal or another competent authority (`directions.sources`). Any other source is refused.
- **Records (50(1A)):** `workflow/records.py` exports per case the hold source (own accord or authority request), hold and release dates, reasons and all correspondence, kept 5 years from the hold. The timeline page has an export button.
- **Grievances (68(9)):** acknowledged and logged on receipt (already the case). A new "Complaints (MIS)" page shows filed, acknowledged on receipt, resolved in time, missed, open and median days.
- **Tests:** `tests/workflow/test_rbi_rules.py`, including YAML edits that change the referral clock, the notice label and the direction sources. The two ADR-048 tests that asserted DECISION_REQUIRED were rewritten to 68(8).

**F. Evidence re-run on the final engine** (1 Dec 2026, at 8f9b866 plus the parametrized day-31 test). The 90-day simulation took 649 s, sensitivity 1,988 s (45 runs) and the bundle 45 s. Seeds 42-46, mean over seeds, old (ADR-046 run) → new:

| Headline (normal staff) | Old | New |
|---|---|---|
| Genuine-customer ₹ held at day 90 | ₹2.9L ± 2.2L | ₹6.8L ± 4.3L |
| Median days to release, genuine customers who explained | 7.5 | 7.8 |
| Median hold days, released cases | 16.5 | 11.0 |
| Cases RELEASED | 90.4 | 86.6 |
| CONTINUED_BY_ORDER | 115.6 | 117.0 |
| INOPERATIVE_RULES | 112.6 | 115.0 |
| ₹ released / ₹ continued | ₹61.9L / ₹92.0L | ₹55.5L / ₹98.4L |
| Mule ₹ released | ₹22.0L | ₹19.4L |
| Deadlines missed | 0 | 0 |
| Stress run: deadlines missed | 48.8 | 50.0 (notice 33.6, decision 14.8, EDD 1.4, grievance 0.2) |
| Escalations | 44.6 | 48.0 |

- **Genuine ₹ held at day 90:** the rise comes almost entirely from police "continue" orders on genuine accounts (₹2.4L → ₹5.5L). The simulator draws those orders at random, whatever the truth. The new referral clock (7 days from the notice, 68(4)) moved referral times, so the random draws landed differently; seeds now range from ₹1.8L to ₹11.7L. INOPERATIVE_RULES on genuine accounts rose from ₹0.5L to ₹1.0L (68(8), no automatic release).
- **Tracing:** unchanged (capture 80.1%, about 1 innocent account a seed, innocent ₹ about ₹0); the rules touch only the SOP engine.
- **Sensitivity flags** (rule unchanged):
  - **Genuine reply rates:** genuine ₹ at day 90 (+75%) is still flagged. Mule ₹ released is no longer flagged.
  - **Victims per mule:** innocent accounts and mule ₹ released (+160%) are flagged. Genuine ₹ at day 90 is no longer flagged.
  - **Request delay:** innocent accounts are flagged. Genuine ₹ at day 90 is no longer flagged.
  - **Police continue-order rate:** still nothing flagged.
  - The "Claims we can make" section was regenerated. Genuine customers who explain are now released in a median of at most 8.0 days at every level (was 8.2).
- **Demo bundle:** rebuilt. The demo picks are unchanged (CASE000016, SIM-REQ000059 at day 7). Seed-42 genuine ₹ at day 90 went from ₹2.0L to ₹3.0L, and the bundle now includes 40 complaints for the MIS page.

## ADR-050: Common random numbers in the 90-day simulation (1 Dec 2026)
**Why:** in ADR-049 F, genuine ₹ held at day 90 moved from ₹2.9L to ₹6.8L, mostly because a rule change shifted event timing, and with it which random draws each case received. That makes rule and arm comparisons noisy.
**Decision:** the customer's reply, the EDD result and each police direction (with their delays) are drawn from a generator keyed by (seed, case, purpose) (`keyed_rng`). A case's draws no longer depend on event timing or on the order other cases drew in.
- **Reply draws:** all are taken up front (`draw_reply`). Turning the reminders on or off changes only what they act on, so both arms see the same draws.
- **Not keyed:** staff timing, stress lateness and grievance draws stay on the seed's shared generator.
- **Tests:** `tests/workflow/test_crn.py`.

**Results** (ed0d9e6; 90-day simulation in 655 s, sensitivity 2,003 s; seeds 42-46). Old = ADR-049 F run (before CRN) → new:

| Normal staff | Old | New |
|---|---|---|
| Genuine ₹ held at day 90 | ₹6.8L ± 4.3L | ₹5.3L ± 5.5L |
| Median days to release (genuine, explained) | 7.8 | 7.6 |
| Median hold, released cases (days) | 11.0 | 11.7 |
| RELEASED / CONTINUED_BY_ORDER / INOPERATIVE_RULES | 86.6 / 117.0 / 115.0 | 85.8 / 123.4 / 109.4 |
| ₹ released / ₹ continued | ₹55.5L / ₹98.4L | ₹57.4L / ₹94.0L |
| Mule ₹ released | ₹19.4L ± 12.2L | ₹19.7L ± 2.2L |
| Deadlines missed (normal / stress) | 0 / 50.0 | 0 / 47.2 (notice 31.6, decision 13.8, EDD 1.8) |
| Escalations | 48.0 | 42.0 |

- **Per-seed genuine ₹ at day 90:** old [3.0, 11.7, 1.8, 10.3, 7.1]L → new [5.3, 5.6, 0.8, 14.0, 0.6]L. CRN doesn't shrink the spread between seeds. That spread is real: it reflects which genuine accounts happen to draw a police "continue" order.
- **Reminders, paired by seed (without → with):** [5.7→5.3, 11.0→5.6, 0.8→0.8, 14.6→14.0, 0.6→0.6]L.
  - Mean effect −₹1.3L. The paired difference's sd is ₹2.3L, against ₹10.5L before CRN.
  - Genuine customers with no or late reply fall from 16.6 to 11.0; median days to release go from 7.3 to 7.6.
  - The comparison is now measurable rather than dominated by re-drawn randomness.
- **Tracing:** unchanged, as expected (capture 80.1%; request delay 96 / 80 / 45%).
- **Sensitivity flags (rule unchanged):**
  - **Genuine reply rates:** genuine ₹ at day 90 (+53%).
  - **Victims per mule:** innocent accounts held, innocent ₹ (rounding-level), genuine ₹ at day 90 (+65%), mule ₹ released (+165%).
  - **Request delay:** innocent accounts held, innocent ₹, mule ₹ released (+63%).
  - **Police continue-order rate:** nothing flagged.
  - The claims were regenerated: genuine customers who explain are released in a median of at most 7.7 days at every level.
- **Demo bundle:** rebuilt with the same picks (CASE000016, SIM-REQ000059). Seed-42 genuine ₹ at day 90 went from ₹3.0L to ₹5.3L.

## ADR-051: Committed demo bundle and hosting (v1.0.1, 1 Dec 2026)
**Why:** a fresh clone or a hosted copy had no bundle (outputs/ is ignored), so the app stopped at "run prepare", and step 8 needed drafting checkpoints.
**Decision:** commit a slim bundle in `demo_data/` (at most 5 MB, each file at most 1 MB: 70 of the 315 cases, chosen as drafted, demo and a per-outcome sample), built from `outputs/` by `python -m mule_sop.app.demo_data`. The app reads `outputs/` when it holds a complete bundle, else `demo_data/`.
- **No raw ids:** label-revealing account ids are replaced by the neutral display ids before writing; the audit chain is rebuilt over the masked events, so `verify()` still passes. Raw model output is left out.
- **Drafts without checkpoints:** `str_files` reads `<case>_referral.json` + `<case>_str_draft.json` when no checkpoint exists. The 20 drafts in `outputs/str/` are tracked; checkpoints stay ignored.
- **Listening address:** `localhost` stays in `.streamlit/config.toml` (ADR-048). Hosting overrides it at launch (`STREAMLIT_SERVER_ADDRESS`), and only with the synthetic demo bundle.
- **Live LLM:** "Generate live" is shown only when a local Ollama answers, so a hosted copy never offers it.
- **Tests:** `tests/app/test_demo_data.py`; a fresh-clone render of every page and the 9 steps.

## ADR-052: App tables and cards that never cut text (v1.0.2, 1 Dec 2026)
**Why:** on the hosted app (plain widgets), `st.metric` and the canvas `st.dataframe` cut values with an ellipsis or clipped them at laptop widths. `st.table` wraps, but renders each cell as Markdown, and some tables show audit text that can include a customer's own words.
**Decision:** `views.table` renders an HTML table with every cell escaped, on one line, so Markdown passes it through as one block and nothing in a cell can render as a link, image or tag (`tests/test_security.py`). Cells wrap at words; `<wbr>` lets ids break after `_` or `-` without changing the copied text. Cards are escaped HTML that wraps (as aml-pipeline's `kpi_card`). A headless sweep at 1024-1440 px checks every page and demo step for cut text and sideways scroll.

## ADR-053: The external score slot is shown as not connected (v1.0.3, 1 Dec 2026)
**Why:** the app showed the bank flow's own fused detection score under "External score (simulated — stands in for MuleHunter or similar)", and the architecture diagram drew a score flowing from the slot into fusion. Nothing is supplied to that slot (`fusion.components.external: false`), so the label overstated what the prototype has. Supersedes the labelling in ADR-047 and the queue column in the Step 11 fixes.
**Decision:**
- The fused score is shown once, as the **detection score** (bank flow; police cases start from a complaint and show their trace confidence instead).
- The **external score** reads "— not connected" for every case, with "slot for MuleHunter or similar; no score supplied, so results contain none".
- The diagram edge from the slot to fusion is labelled "optional, not connected" (dashed; Archify has no dotted style).
- No result in `docs/CLAIMS.md` or `docs/REPORT.md` contains an external component.
- **Test:** `test_external_field_is_never_the_fused_score`.

## ADR-054: Package renamed to rbi-debit-hold-sop; AML platforms named generically (3 Dec 2026)
**Decision:** the distribution name matches the repo (`rbi-debit-hold-sop`; the import name stays `mule_sop`). Docs say "AML platforms" without naming a product. The referral packages, STR drafts and demo bundle were regenerated with `scripts/run_str_eval.sh` and `python -m mule_sop.app.demo_data`.
- **Case set:** the current simulation refers a different first 20 cases than the 30 Nov STR run, so 10 case files were replaced. The demo pick moved from CASE000016 to CASE000008 (same rules, ADR-047); the late request stays SIM-REQ000059.

## Pending
- Tracing: holds merged across complaints (done, ADR-046); the likely-innocent day rule can be met by a 72 h fan-in (ADR-038).
- India STR format (ADR-010): drafts are labelled "format to be aligned with FIU-IND requirements" (ADR-043).
- Provenance: separate tracks chosen (ADR-033); matching simulated timing/amounts to IBM only if needed later.
- GNN in fusion: IBM track first, held-out test period with as-of graphs (ADR-044); off in production (confirmatory test on seeds 67-89: no claim). GNN testing stopped; 8b (simulated-graph fine-tune) is on the roadmap (ADR-045).
- BAF onboarding sampling in the simulator (`baf.enabled`, off until BAF data is available).
