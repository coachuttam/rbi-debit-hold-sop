# Regulatory requirements

**Primary rule set:** Reserve Bank of India (Commercial Banks - Know Your Customer) Second Amendment Directions, 2026: **RBI/2026-27/311, DoR.AML.REC.No.263**, issued **27 Nov 2026**, effective **1 Jul 2027** (earlier adoption allowed). They replace the draft of 11 Sep 2026. Clause numbers below (68, 50(1A), footnote 1) and definitions (cl. 5(2)) refer to this text.

**Scope:** the same rules are issued separately for commercial banks (RBI/2026-27/311), small finance banks (RBI/2026-27/312), local area banks (RBI/2026-27/313), regional rural banks (RBI/2026-27/314), urban co-operative banks (RBI/2026-27/315) and payments banks (RBI/2026-27/316). No version for NBFCs has been found.

**What the rules cover:** "highly suspicious" transactions and accounts. That means accounts used as money mules, accounts used on the customer's own behalf for fraud, and terrorist financing. This prototype implements the mule case.

**Verification:** every row was checked by the owner against the official RBI PDF on **1 Dec 2026**.

**Definitions used** (cl. 5(2) of the directions; see the PDF for their wording): (via) for the amount and account holds (R3); (viia) and (viib); (viiia) Jurisdictional Police Authority (R8); (ixa) and (ixb).

## Requirement → feature map (commercial banks)

| # | Requirement | Feature | Config key | Verified |
| --- | --- | --- | --- | --- |
| R1 | Identify highly suspicious transactions/accounts with technology and/or other solutions based on **objective parameters**, limiting misidentification of genuine customers | A Detection, B Profile check, explanations | `detection.*` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(1) |
| R2 | Hold only with a **high degree of suspicion** and approval at an **appropriately higher level** | Maker-checker approval step | `approval.min_level` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(2) |
| R3 | Hold may be on the **amount** or the **account**; **mechanical account-level holds to be avoided** | C Hold calculator (amount default); second approver for account holds | `hold.default_scope`, `hold.account_level_requires_second_approver` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(2), def. 5(2)(via) |
| R4 | Notify customer **promptly**, digitally if mobile/email on record; otherwise by **end of next working day**. Include reasons, removal process, officer contact, and request for explanation. RBI says "promptly" and sets no hour limit: the **4-hour** digital notice is **bank policy** (configurable), shown as "bank policy — RBI says 'promptly'"; escalated at 2 hours if not sent | E Notification generator; D notice deadline | `notice.digital_deadline_hours`, `notice.physical_deadline`, `notice.must_include` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(3) |
| R5 | Customer explanation within **7 calendar days** from the **hold** | D timer `explanation` | `timers.explanation_days: 7`, `timers.explanation_starts_from: hold` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(3) |
| R6 | Bank decision within **7 calendar days** of **receiving the explanation**: remove, or continue and report to the Jurisdictional Police Authority | D timer `decision` | `timers.decision_days: 7` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(4) |
| R7 | No response within **7 days of the notice**: hold continues and the bank reports to the Jurisdictional Police Authority with reasons | D timer `no_response_referral` → REFERRED | `timers.no_response_referral_days: 7` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(4) |
| R8 | **Jurisdictional Police Authority**: the police station the complaint was routed to via NCRP-CFCFRMS, else the station with jurisdiction over the servicing branch | G Referral package (`referred_to`) | `referral.target`, `referral.channel`, `referral.fallback` | ✅ Verified (official PDF, 1 Dec 2026), def. 5(2)(viiia) |
| R9 | **Enhanced due diligence** after referral | D state `EDD_IN_PROGRESS` | — | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(6) |
| R10 | Release on **day 31 counted from the referral** only if **no qualifying direction** arrived **and** EDD is satisfactory; otherwise (EDD unsatisfactory or unfinished) the hold **continues under inoperative-account rules**. No automatic release; an unfinished EDD raises a "complete EDD" alert | D timer `police_window` → RELEASED or INOPERATIVE_RULES | `timers.police_window_days: 30`, `timers.on_release_blocked` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(8) |
| R11 | Comply with directions from the **police, a court, a tribunal or another competent authority**; notify the customer | D `authority_direction` (other sources refused) + customer notice | `directions.sources` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(7) |
| R12 | Keep hold records (dates, reasons, customer and police correspondence) for **5 years** from the hold | F Audit log | `records.retention_years: 5` | ✅ Verified (official PDF, 1 Dec 2026), cl. 50(1A) |
| R13 | Grievance redress (detailed in R20–R23) | H Grievance tracker | `grievance.resolution_days: 30` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(9) |
| R14 | Banks may review holds placed before the SOP and align them | Bulk review screen (later) | — | ✅ Verified (official PDF, 1 Dec 2026), footnote 1 |
| R15 | No-response referral clock: **7 days from the notice**, separate from the explanation clock (7 days from the hold) | D timer `no_response_referral` | `timers.no_response_referral_days: 7` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(4) |
| R16 | Notify the customer of the **bank's decision** on the explanation | D `CUSTOMER_NOTICE` (decision); E `render_update` | — | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(5) |
| R17 | Notify the customer when acting on an **authority direction** | D `CUSTOMER_NOTICE` (direction) | `directions.sources` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(7) |
| R18 | Notify the customer of the **day-31 outcome** (release, or hold continued under inoperative rules) | D `CUSTOMER_NOTICE` (outcome) | — | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(8) |
| R19 | Hold records: **source of the hold** (bank's own accord or an authority's request), **hold and release dates**, **reasons**, **all correspondence**; kept **5 years from the hold** | F audit log; `workflow/records.py` export | `records.retention_years: 5` | ✅ Verified (official PDF, 1 Dec 2026), cl. 50(1A) |
| R20 | Nodal officers at **Regional, Zonal and Head Office** level | H grievance tracker (nodal officer in `configs/bank.yaml`; one level in the prototype) | `bank.yaml: nodal_officer` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(9)(i) |
| R21 | Nodal officer details on the **website and in all branches** | Notices carry the nodal officer contact (bank publishes the website/branch details) | `bank.yaml: nodal_officer` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(9)(ii) |
| R22 | Complaints **acknowledged on receipt** and **resolved within 30 calendar days** | H grievance tracker (`GRIEVANCE_ACKNOWLEDGED` on receipt; due date) | `grievance.resolution_days: 30` | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(9)(iii) |
| R23 | **Complaints MIS** | App page "Complaints (MIS)" | — | ✅ Verified (official PDF, 1 Dec 2026), cl. 68(9)(iv) |

**Not in the final text (as reported):** a ₹1,000 threshold, an AI/ML mandate, an absolute maximum hold length, or STR rules. STR duties under existing AML law still apply, so G drafts STRs where the analyst decides one is needed.

**Resolved (official text):** the explanation is due 7 days from the hold (68(3)), and the no-response referral 7 days from the notice (68(4)). Both clocks are implemented (R5, R15).

## Related Indian rules

- **MHA SOP for NCRP-CFCFRMS (2 Jan 2026):** covers police-initiated holds, lien to the disputed amount, refunds. Relevant to the "incoming police request" workflow.
- **PMLA 2002 and FIU-IND reporting:** STR obligations.
- **DPDP Act, 2023:** personal data handling (see SECURITY.md).

## Middle East (later)

| Country | Point (from Clari5's regulatory summary; verify against originals) |
| --- | --- |
| Saudi Arabia (SAMA) | Circular calls for mule account identification, dormancy monitoring, blacklisting, payee verification |
| Qatar (QCB) | Expects AI for fraud detection and prevention (Sep 2024) |
| UAE (CBUAE) | Notice CBUAE/FCMCP/2025/3057 (23 May 2025): stronger authentication; bank liability for improperly authenticated transfers |

Each country gets its own `configs/policy/<country>.yaml`. Code stays the same.

## Sources

- RBI press release, 27 Nov 2026: https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64062
- Official text: RBI/2026-27/311, DoR.AML.REC.No.263 (official RBI PDF, checked 1 Dec 2026). An earlier secondary reproduction (TaxGuru) is no longer used.
- Superseded draft (11 Sep 2026): https://www.rbi.org.in/scripts/bs_viewcontent.aspx?Id=5170
- Clari5 Middle East summary: https://www.clari5.com/?p=58699
