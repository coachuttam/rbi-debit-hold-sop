# Architecture

## Overview

```
                 Inputs
 ┌──────────────┬───────────────┬────────────────┬──────────────────┐
 │ Core banking │ Digital       │ External scores│ Police requests  │
 │ txns, KYC    │ device, login │ MuleHunter etc │ NCRP-CFCFRMS     │
 └──────┬───────┴──────┬────────┴───────┬────────┴────────┬─────────┘
        ▼              ▼                ▼                 ▼
 ┌────────────────────────── Mule SOP Module ──────────────────────────┐
 │  A Detection ──► B Profile check ──► C Fund tracing ──► Approval    │
 │       (score + reasons)                (hold amount)    (maker-     │
 │                                                          checker)   │
 │                                                             │       │
 │  D SOP workflow (timers) ◄──────────────────────────────────┘       │
 │       │                                                             │
 │       ├──► E Notices   ├──► G Referral + STR draft   ├──► F Audit   │
 │       └──► H Grievances                                             │
 └─────────────────────────────────────────────────────────────────────┘
        ▼              ▼                ▼                 ▼
   Hold/release   Customer notice   STR (FIU-IND)    Referral + MIS
   in core banking
```

## Reuse from existing repos (read-only, imported as packages)

| Need | Source |
| --- | --- |
| GNN model + transfer learning | `aml-gnn-transfer` (Multi-GIN / Multi-PNA) |
| IBM AML loaders, features | `aml-gnn-transfer`, `aml-pipeline` |
| Explainability (SHAP, GNN) | `aml-pipeline` |
| Grounded case notes, LLM investigator, Ollama setup | `aml-pipeline` (V2) |

Exact module paths are recorded in `docs/DECISIONS.md` after the Part 1 code review.

## Package layout

```
src/mule_sop/
  config.py        load .env + YAML (pydantic settings)
  schemas.py       shared pydantic models (Account, Txn, Case, Hold, Event)
  simulator/       build synthetic mule data on IBM AML
  detection/       onboarding.py, behaviour.py, graph.py (wraps GNN), fusion.py
  profile/         mismatch.py
  tracing/         graph_trace.py, hold_calculator.py
  workflow/        state_machine.py, timers.py, audit.py, grievance.py
  reporting/       notices.py, referral.py, str_draft.py (Ollama)
  app/             streamlit_app.py (demo UI)
```

## Core data contracts (`schemas.py`)

| Model | Key fields |
| --- | --- |
| `Account` | `account_id`, `open_date`, `declared_income`, `occupation`, `device_id`, `phone_id`, `synthetic` |
| `Transaction` | `txn_id`, `ts`, `from_acct`, `to_acct`, `amount`, `channel` |
| `RiskScore` | `account_id`, `score`, `components{onboarding, behaviour, graph, external}`, `reasons[]` |
| `HoldProposal` | `account_id`, `scope (amount/account)`, `amount`, `trace_path[]`, `confidence`, `reasons[]` |
| `Case` | `case_id`, `account_id`, `state`, `hold`, `deadlines{}`, `events[]` |
| `AuditEvent` | `event_id`, `case_id`, `ts`, `actor`, `action`, `payload_hash` |

## Runtime

| Task | Where |
| --- | --- |
| Code, tests, small samples | Laptop (8 GB), data under 200k transactions (ADR-016) |
| Simulator full run, GNN training | Google Colab GPU; data on Google Drive |
| LLM drafts | Ollama, local |
| Demo | Streamlit, local (or Hugging Face Spaces with precomputed outputs only) |

## Target production integration (not built)

- Runs inside an AML platform (such as AMLOCK); reads core banking via its APIs; places holds via the core banking system's hold API (core banking such as Kastle or iMAL, or another core).
- CFCFRMS integration for incoming requests and outgoing referrals.
- STR filing through the AML platform's regulatory reporting.
- All on-prem; no customer data to third-party services.
