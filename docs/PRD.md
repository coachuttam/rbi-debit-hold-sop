# PRD: AMLOCK Mule SOP Module

**Owner:** Uttam Kumar · **Status:** prototype complete; RBI rules verified against RBI/2026-27/311 · **Updated:** 1 Dec 2026
**Live version:** https://claude.ai/artifact/Qwaac4LLU7zXQ5iDu2r9RV (this file mirrors it for the repo)

## 1. Summary

An add-on to Azentio AMLOCK that turns a mule alert into a debit hold the bank can defend to a regulator. It is built for the RBI's final directions on highly suspicious accounts and transactions (money mules, accounts used on the customer's own behalf, terrorist financing): the Reserve Bank of India (Commercial Banks - Know Your Customer) Second Amendment Directions, 2026 (RBI/2026-27/311, DoR.AML.REC.No.263; issued 27 Nov 2026, effective 1 Jul 2027). The same rules are issued for commercial, small finance (RBI/2026-27/312), local area, regional rural (RBI/2026-27/314), urban co-operative and payments banks. This prototype implements the mule case.

Banks must identify highly suspicious transactions and accounts using objective parameters, place holds only with a high degree of suspicion and higher-level approval, avoid mechanical account-level holds, and follow fixed deadlines (explanation within 7 days of the hold; referral to the Jurisdictional Police Authority if there's no response within 7 days of the notice; decision within 7 days of the explanation; on day 31 after the referral, release only with no direction and a satisfactory EDD, otherwise the hold continues under inoperative-account rules). Detection tools such as RBI's MuleHunter.AI score accounts; their public material doesn't describe running this response.

**Pitch:** MuleHunter gives a score. This module turns the score into a lawful, explainable, auditable action without freezing innocent customers.

## 2. Problem

- **Scale:** about 4.5 lakh mule accounts frozen in one year (Business Standard, Nov 2024, citing I4C). A 2024 report put mule-opened accounts at 0.5–1% of new accounts.
- **New legal clock:** the RBI directions set deadlines for every hold (see [REGULATORY.md](REGULATORY.md)).
- **Over-tracing:** automated CFCFRMS tracing can hold genuine funds deep in the trail. LiveLaw reports a ₹13.5 lakh hold at layers 9–10 that included a client advance. Clari5 reports cash-out usually happens between the 2nd and 5th account.
- **Middle East:** SAMA, QCB and CBUAE are tightening fraud and mule controls. MuleHunter is India-only.

## 3. Goals and non-goals

**Goals**
1. Compliance with the RBI SOP by 1 Jul 2027, with every deadline tracked.
2. Hold only the amount traced to fraud, with a reason for every rupee.
3. An explanation for every flag; referral and STR drafts for analysts.
4. Accept any detection source (MuleHunter, Clari5, AMLOCK rules, own models).
5. Other countries by configuration only.

**Non-goals:** replacing detection vendors; behavioural biometrics; NBFCs (no direction found); automatic holds without human approval.

## 4. Users

| User | Needs |
| --- | --- |
| Fraud/mule analyst | Ranked queue, reasons, suggested hold amount |
| Approver (senior officer) | Approve or reject holds with evidence |
| Compliance officer | Policy settings, deadlines, referrals, STRs, audit |
| Nodal/grievance officer | Complaints resolved within 30 days |
| Customer | Clear notice: reason, release process, contact |
| Auditor/regulator | Proof each hold followed the SOP |

## 5. Main workflow

1. A credit arrives; A + B + links to reported accounts produce a score with reasons.
2. Above threshold, a case opens with a suggested hold amount from C.
3. Approver signs off (maker-checker). Hold placed in core banking (amount by default). Customer notified promptly.
4. 7-day explanation window.
5. Within 7 days of the explanation: release, or continue and refer to police. No reply: continue and refer.
6. After referral: enhanced due diligence. No police direction in 30 days and EDD satisfactory → release on day 31.
7. Every step logged; records kept 5 years.

**Second workflow:** an incoming CFCFRMS police request. C traces the funds and flags likely-innocent accounts deep in the trail for review.

## 6. Requirements

| ID | Component | Priority |
| --- | --- | --- |
| A | Detection layer: onboarding, behaviour, GNN and external scores, with reasons (GNN explained by an evidence subgraph) | P0 |
| B | Profile check: activity vs declared income/occupation | P0 |
| C | Fund tracing + hold calculator: hop-by-hop, confidence decay, hold per account | P0 |
| D | SOP workflow engine: states and timers, per-country config | P0 |
| E | Notification generator | P1 (screen) |
| F | Case log and audit, 5-year retention | P1 (screen) |
| G | Referral + STR draft (local LLM, evidence citations) | P0 |
| H | Grievance tracker (30 days) | P2 (screen) |

Rules for all components: maker-checker approval; explanations on every flag; regulatory values in config; data stays on-prem.

## 7. Success metrics (demo)

| Metric | Target |
| --- | --- |
| SOP deadlines missed | 0 in a simulated 90-day run |
| Funds left usable vs whole-account freeze | Reported |
| Innocent accounts held (simulated look-alikes) | Lower than a naive "trace every hop" baseline |
| Median days from opening to flag | Lower than a rules-only baseline |
| STR draft time | Under 1 minute |
| Flags and holds with written reasons | 100% |

## 8. Competition

| Player | Gap this module fills |
| --- | --- |
| MuleHunter.AI (RBIH) | Public material describes detection only; used here as an input |
| Clari5 (Perfios) | Closest competitor; separate platform banks must connect to core banking |
| Cashfree Mule Sentinel | Account-opening gate only |
| BioCatch, Feedzai, Group-IB, Bureau | Signals; taken as inputs |
| AMLOCK Fraud (today) | No mule-specific features or SOP workflow found publicly |

## 9. Build plan (4 weeks, from 30 Nov 2026)

1. Simulator; retrain existing GNN on mule labels; BAF onboarding model.
2. Profile check (B); fund tracing + hold calculator (C).
3. SOP workflow engine (D); referral/STR templates on existing LLM (G).
4. Dashboard; evaluation against baselines; demo story.

CEO meeting follows the working demo.

**Status (1 Dec 2026):** built end to end on synthetic data (ADR-001 to ADR-050):
- **Done:** detection (A, B), tracing and hold calculator (C), SOP engine with the verified 68(x) clocks (D), notices (E), audit store and 50(1A) export (F), referral packages and STR drafts (G), grievances with the 68(9) MIS (H), and the offline demo app.
- **Changed:** the GNN was tested and stays off (ADR-044/045); the BAF onboarding model waits for data.
- **Results:** `docs/REPORT.md`. Claims: `docs/CLAIMS.md`.

**Roadmap (deferred, not in the demo):**
- **Legacy-hold review** (footnote 1 of the directions): banks may review holds placed before the SOP and align them. Planned as a bulk review screen over existing holds (REGULATORY.md R14).
- **8b, GNN fine-tune on the simulated mule graph** (ADR-045). Deferred for two reasons. The GNN added no measurable recall over fusion on the IBM track (fresh-seed confirmatory test, ADR-044). And on the simulated track a probe using only the simulator's planted timing scores AUC 0.97 (ADR-034), so graph results there would be hard to trust. The GNN stays off in production fusion.

## 10. Risks and open questions

**Known limitations:**
- **Audit log:** tamper-evident, not tamper-proof. The hash chain has no key, so someone with write access to the database could rebuild it. Production needs HMAC with an external key plus WORM storage or external anchoring (DESIGN §4).
- **GNN notebook:** its Colab downloads aren't pinned (micromamba "latest", repo at HEAD, unhashed wheels); see `notebooks/README.md`.
- **Simulated ledger:** it ignores holds, so held money can still leave in the data. In production, core banking enforces the hold (DESIGN §3).

See the live PRD. Key items: build from the official RBI text, not summaries; avoid wrong holds; many Indian banks use other core systems (API integration); synthetic data realism; ask Azentio about Kastle/iMAL hold APIs and any existing CFCFRMS integration.
