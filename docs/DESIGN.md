# Design

## 1. Mule lifecycle simulator

IBM AML gives a transaction graph with laundering labels but no account-opening data, KYC or mule lifecycle. The simulator adds them. All parameters live in `configs/simulator.yaml`, each with a comment explaining the assumption.

| Step | What it adds |
| --- | --- |
| Account attributes | `open_date`, `declared_income`, `occupation`, `account_type`, `device_id`, `phone_id` |
| Onboarding profile | Sample a BAF row per account; fraud-labelled BAF rows go more often to mule accounts |
| Mule lifecycle | Quiet period (days) → fan-in from many new senders → pass-through within 24h (`fast`) or over 3–7 days (`slow_drain`) → drain to near zero; activity anchored in the data span, 25% on old dormant accounts (ADR-017) |
| Mule rings | Groups of mules share devices/phones and forward to common beneficiaries |
| Genuine look-alikes | Students (many small credits from family), small merchants (many payers), salary accounts; label `genuine` |
| Noise | Random timing jitter, partial drains, dormant-then-active genuine accounts |
| Police requests | Victim → mule → ... chains with a reported amount, for tracing tests |

Every synthetic row carries `synthetic=True`. Code: `src/mule_sop/simulator/`, run with `python -m mule_sop.simulator.run`.

**Account-level aggregation:** `detection/windows.py` turns transactions into account features per window from `open_date` and per trailing as-of window before the score date (ADR-012, ADR-014); lengths in `configs/detection.yaml` (1/3/7/14 days on HI-Small, 7/30/90 in production; ADR-018). Used to check the simulated lifecycle and as behaviour-model input.

## 2. Detection (A) and profile check (B)

| Signal | Model | Explanation |
| --- | --- | --- |
| Onboarding | LightGBM on BAF features | SHAP top factors |
| Behaviour (7/30/90-day windows from `open_date`, `detection/windows.py`) | LightGBM on features: days to first big credit, unique senders, pass-through ratio, drain speed, round amounts, night share | SHAP |
| Graph | Existing GNN from `aml-gnn-transfer`, fine-tuned on mule labels, scored by account age | Evidence subgraph (`evidence_flow`: money in/out, neighbours, shared devices) + GNN second-opinion line (`gnn_scores.second_opinion_text`); no GNNExplainer (ADR-009) |
| External | Score from MuleHunter, Clari5 or an AML platform (such as AMLOCK) as a feature (optional; missing allowed). Slot only in this prototype: not connected, no score supplied | Passed through as a named reason |
| Profile mismatch (B) | Rule: credits in window ÷ (declared income × window/365); occupation-based expected activity | Plain sentence: "₹40L credited in 90 days vs ₹6L/yr declared (27×)" |

**Fusion:** logistic regression (stacking) over the component scores, so weights are readable. Output: `score` + top 3 reasons in plain words.

## 3. Fund tracing + hold calculator (C)

Goal: for a reported fraud amount, find where the money went and how much to hold in each account, without catching genuine funds.

**Algorithm (breadth-first over the transaction graph, forward in time):**

1. Start at the victim's debit with amount `X`, confidence `c = 1.0`.
2. At each account, split the traced amount across outgoing transfers made **after** the inflow, using the allocation rule (config):
   - `proportional` (default): traced share = traced inflow ÷ total balance at that time
   - `fifo`, `lifo`: order-based alternatives. `lifo` is a supported bank-policy option: in the simulated tests it held no innocent account, at about 3 points less capture (ADR-046)
   - `lowest_intermediate_balance`: traced amount can't exceed the lowest balance between inflow and now
3. Multiply confidence by `decay` per hop (0.85). The share-of-funds factor was removed (ADR-038): under `proportional` the amount already shrinks by that share.
4. Stop when confidence < `min_confidence`, hops > `max_hops`, or the amount falls below `min_amount`.
5. **Hold per account** = min(traced amount still in the account, current balance).
6. **Likely-innocent flag:** long account history + steady genuine activity + traced share below a threshold (e.g. under 10% of inflows) → "review before holding".

Outputs a `HoldProposal` per account with `trace_path`, `confidence` and reasons. The analyst sees it on the graph view.

**Several complaints on one account (ADR-046):** each complaint adds its own hold line. A new line is capped at the balance minus the active lines, so the ledger total never exceeds the balance. Each complaint is released or continued on its own, and the case closes when no line is active.

**Limitation: held money can still leave in the simulation.** The simulated transaction data is historical and ignores holds, so money already under a hold can still leave the account in the data. A later complaint can then find earlier lines above the current balance; this happened about 5 times a seed (ADR-046). The engine guarantees the cap only when a line is placed. In production, the core banking system enforces the hold (lien or debit freeze), so held money can't leave and the gap doesn't arise. The integration must place the hold in core banking, not only in this system's ledger.

**Baseline for evaluation:** "trace every hop and hold the full disputed amount wherever found". Compare innocent accounts held and funds left usable.

## 4. SOP workflow engine (D)

State machine (transitions and timers from `configs/policy/*.yaml`):

```
FLAGGED → PROPOSED ──reject──► CLOSED_NO_ACTION
             │approve (maker-checker)
             ▼
        HOLD_PLACED → NOTIFIED → AWAITING_EXPLANATION
                                   │            │
                     explanation   │            │ no reply by day 7
                     received      ▼            ▼
                              UNDER_DECISION   REFERRED
                       release ◄─┤  │continue      │
                                 │  └──────────► REFERRED
                                 ▼                 │
                              RELEASED        EDD_IN_PROGRESS
                                                   │
                          police direction ◄───────┤ day 31, no direction
                          ▼                        ▼
                  CONTINUED_BY_ORDER     EDD ok → RELEASED
                                         EDD not ok → INOPERATIVE_RULES
```

- Any state can receive `AUTHORITY_DIRECTION` (police, court, tribunal) → follow it and notify the customer.
- Timers are computed from event timestamps in **calendar days**. A daily job checks due timers and raises tasks.
- Every transition writes an `AuditEvent` (append-only).
- **Known limitation: tamper-evident, not tamper-proof.** Each event carries a payload SHA-256 and a chain hash, and SQLite triggers refuse UPDATE and DELETE, so `verify()` catches casual edits. The hashes have no secret key, though: anyone who can write the database file can drop the triggers and recompute the whole chain. The app's "audit chain verified" badge means intact, not proven untampered. Production: a keyed chain (HMAC with a key held outside the app, e.g. an HSM or KMS), with the log or periodic chain heads written to WORM storage or an external timestamping service (ADR-048).
- Tests cover each deadline edge: day 6/7/8 for explanation and decision; day 30/31/32 for release.

## 5. Reporting (E, G)

- **Notices (E):** template per channel (SMS, email, letter) with reasons, removal process, officer contact, explanation request.
- **Referral (G):** structured package: case facts, trace path, reasons, hold details, timeline.
- **STR draft (G):** local LLM via Ollama. The prompt holds case facts in delimited blocks; the model must cite a fact ID for each sentence. A checker flags uncited sentences. The analyst edits and approves.

## 6. Demo UI (Streamlit)

| Screen | Content |
| --- | --- |
| Case queue | Ranked cases: score, top reason, account age, suggested hold, next deadline |
| Case detail | Reasons, profile mismatch sentence, graph view with trace path, hold calculator result, approve/reject |
| Case timeline | SOP steps with dates and countdowns; notice previews |
| Police request | Incoming request → trace → per-account hold proposals with likely-innocent flags |
| Policy settings | Read-only view of the active policy YAML (India / SAMA) |
| Reports | Referral package and STR draft with citations |

Design principles: one decision per screen; every number has a reason next to it; deadlines always visible; genuine-customer risk shown as clearly as fraud risk.
