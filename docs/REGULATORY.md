# Regulatory requirements

**Primary rule set:** RBI amendment directions on suspected money mule accounts, issued **27 Nov 2026**, effective **1 Jul 2027** (earlier adoption allowed). They replace the draft of 11 Sep 2026.

Separate directions apply to commercial banks (RBI/2026-27/311), local area banks (RBI/2026-27/313), urban co-operative banks (RBI/2026-27/315) and payments banks (RBI/2026-27/316). No version for NBFCs has been found.

> **Source status:** the table below is based on TaxGuru's reproduction of the commercial banks text and on RBI's press release. Before building the workflow engine, check every row against the official RBI PDF and its feedback annex, and update the `Verified` column.

## Requirement → feature map (commercial banks)

| # | Requirement | Feature | Config key | Verified |
| --- | --- | --- | --- | --- |
| R1 | Identify highly suspicious transactions/accounts with technology and/or other solutions based on **objective parameters**, limiting misidentification of genuine customers | A Detection, B Profile check, explanations | `detection.*` | ☐ |
| R2 | Hold only with a **high degree of suspicion** and approval at an **appropriately higher level** | Maker-checker approval step | `approval.min_level` | ☐ |
| R3 | Hold may be on the **amount** or the **account**; **mechanical account-level holds to be avoided** | C Hold calculator (amount default); second approver for account holds | `hold.default_scope`, `hold.account_level_requires_second_approver` | ☐ |
| R4 | Notify customer **promptly**, digitally if mobile/email on record; otherwise by **end of next working day**. Include reasons, removal process, officer contact, and request for explanation. "Promptly" is the bank's interpretation: digital notice within **4 hours** of the hold (configurable, VERIFY against official text); escalated at 2 hours if not sent | E Notification generator; D notice deadline | `notice.digital_deadline_hours`, `notice.physical_deadline`, `notice.must_include` | ☐ |
| R5 | Customer explanation within **7 calendar days** from the hold | D timer `EXPLANATION_DUE` | `timers.explanation_days: 7` | ☐ |
| R6 | Bank decision within **7 calendar days** of receiving the explanation: remove, or continue and report to police | D timer `DECISION_DUE` | `timers.decision_days: 7` | ☐ |
| R7 | No explanation: hold continues and bank reports to jurisdictional police with reasons | D transition `NO_REPLY → REFERRED` | — | ☐ |
| R8 | Jurisdictional police = station the case is routed to via NCRP-CFCFRMS, else the station covering the servicing branch | G Referral package | `referral.channel` | ☐ |
| R9 | **Enhanced due diligence** after referral | D state `EDD_IN_PROGRESS` | — | ☐ |
| R10 | Release on **day 31** if no continuation direction within **30 calendar days** of referral **and** EDD is satisfactory; otherwise continue under inoperative-account rules. **EDD still unfinished on day 31** is not settled by the text: the bank's interpretation is to escalate and move the case to `DECISION_REQUIRED` for a human decision (configurable: `release` or `inoperative_account_rules`). **VERIFY** against the official text | D timer `RELEASE_DUE`; state `DECISION_REQUIRED` | `timers.police_window_days: 30`, `timers.on_edd_unfinished: decision_required` | ☐ |
| R11 | Comply with directions from police, competent authorities, courts or tribunals; notify customer promptly | D transition `AUTHORITY_DIRECTION` | — | ☐ |
| R12 | Keep hold records (dates, reasons, customer and police correspondence) for **5 years** from the hold | F Audit log | `records.retention_years: 5` | ☐ |
| R13 | Nodal officers named on website and in branches; complaints acknowledged and resolved within **30 calendar days**; tracking log | H Grievance tracker | `grievance.resolution_days: 30` | ☐ |
| R14 | Banks may review holds placed before the SOP and align them | Bulk review screen (later) | — | ☐ |

**Not in the final text (as reported):** a ₹1,000 threshold, an AI/ML mandate, an absolute maximum hold length, or STR rules. STR duties under existing AML law still apply, so G drafts STRs where the analyst decides one is needed.

**Open point:** the explanation window is described as 7 days "from the date of the debit hold" and the no-reply rule as 7 days "of notifying the customer". When notice is next-day (physical), these differ by one day. Make the start event configurable (`timers.explanation_starts_from: hold | notice`) and confirm against the official text.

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
- Text of RBI/2026-27/311 (TaxGuru): https://taxguru.in/rbi/rbi-commercial-banks-customer-amendment-directions-2026.html
- Superseded draft (11 Sep 2026): https://www.rbi.org.in/scripts/bs_viewcontent.aspx?Id=5170
- Clari5 Middle East summary: https://www.clari5.com/?p=58699
