# Decision log

Short records of design choices. Add one entry per decision: date, decision, why, consequences.

## ADR-001: New repo that imports existing work (30 Nov 2026)
**Decision:** build in `amlock-mule-sop`; import `aml-pipeline` and `aml-gnn-transfer` as editable packages; never modify them.
**Why:** keeps the finished pipeline demo safe; reuses the GNN, explanations and LLM investigator; shows a clear progression.
**Consequence:** copy code only when a change is unavoidable, and note it here.

## ADR-002: Build to the final RBI directions, not the draft (30 Nov 2026)
**Decision:** use the 27 Nov 2026 directions (7/7/30/day-31 timers, no ₹1,000 threshold, higher-level approval).
**Why:** the September draft is superseded.
**Consequence:** all values in `configs/policy/india_rbi_2026.yaml`; verify against the official PDF (REGULATORY.md).

## ADR-003: Amount-level hold by default; humans approve every hold (30 Nov 2026)
**Decision:** the system only proposes holds; maker-checker approval places them; account-level holds need a second approver.
**Why:** RBI says avoid mechanical account-level holds and requires higher-level approval; protects genuine customers.

## ADR-004: Local LLM via Ollama for drafts (30 Nov 2026)
**Decision:** reuse the pipeline V2 Ollama setup for referral and STR drafts.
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

## Pending
- Record reusable module paths from the Part 1 code review.
- Tracing allocation rule default (proportional) to be confirmed after evaluation.
