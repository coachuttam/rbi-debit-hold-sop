# Referral package CASE000008

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0499` (student, opened 2022-08-09)
- Flow: police; state: REFERRED; generated 2022-09-11T03:53:04.353079
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹46,015 of the ₹2.9L balance traced from complaint SIM-REQ000040 via 2 hops; confidence 0.85.
- Path: ACC-0042 -> ACC-0499.
- ₹31,380 of the ₹24.5L balance traced from complaint SIM-REQ000039 via 2 hops; confidence 0.85.
- Path: ACC-0109 -> ACC-0499.
- ₹4,241 of the ₹3.5L balance traced from complaint SIM-REQ000041 via 2 hops; confidence 0.85.
- Path: ACC-0308 -> ACC-0499.

## Complaints, trace paths and alerts
- SIM-REQ000040: victim `SIM-VIC001555` reported ₹47,427.79 (txn SIM-TXN001738, 2022-09-03 05:59:01.143343346)
- SIM-REQ000039: victim `SIM-VIC001603` reported ₹34,669.43 (txn SIM-TXN001788, 2022-09-07 04:46:19.894247475)
- SIM-REQ000041: victim `SIM-VIC001623` reported ₹31,265.67 (txn SIM-TXN001811, 2022-09-05 20:35:14.626021381)
- Path for SIM-REQ000040: ACC-0042 -> ACC-0499 (confidence 0.85)
- Path for SIM-REQ000039: ACC-0109 -> ACC-0499 (confidence 0.85)
- Path for SIM-REQ000041: ACC-0308 -> ACC-0499 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T05:59:01.143343346 | SIM-VIC001555 | ACC-0042 | ₹47,427.79 | UPI | SIM-TXN001738 |
| 2022-09-03T20:22:41.056771177 | ACC-0042 | ACC-0499 | ₹290,710.58 | UPI | SIM-TXN001749 |
| 2022-09-05T20:35:14.626021381 | SIM-VIC001623 | ACC-0308 | ₹31,265.67 | NEFT | SIM-TXN001811 |
| 2022-09-07T04:46:19.894247475 | SIM-VIC001603 | ACC-0109 | ₹34,669.43 | UPI | SIM-TXN001788 |
| 2022-09-07T17:04:33.838596150 | ACC-0308 | ACC-0499 | ₹1,153,980.72 | NEFT | SIM-TXN001834 |
| 2022-09-07T20:59:40.805649472 | ACC-0109 | ACC-0499 | ₹533,559.41 | UPI | SIM-TXN001790 |

## Hold ledger
- SIM-REQ000040: ₹46,014.88, placed 2022-09-03T23:19:19.147367, active
- SIM-REQ000039: ₹31,379.72, placed 2022-09-08T03:26:28.282990, active
- SIM-REQ000041: ₹4,240.66, placed 2022-09-08T22:35:24.518427, active

## Deadlines
- notice: 2022-09-04T03:19:19.147367
- explanation: 2022-09-10T23:59:59.999999
- no_response_referral: 2022-09-10T23:59:59.999999
- decision: 2022-09-16T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-03T21:33:01.936510 system:ncrp: FLAGGED
- 2022-09-03T21:33:01.936510 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-03T23:19:19.147367 checker:officer-2: APPROVED
- 2022-09-03T23:19:19.147367 system: PROPOSED->HOLD_PLACED
- 2022-09-03T23:19:19.147367 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-03T23:19:19.147367 system:notices: CUSTOMER_NOTICE
- 2022-09-03T23:19:19.147367 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T00:00:00 system:notices: REMINDER_SENT
- 2022-09-07T23:52:38.976587 system:ncrp: ANOTHER_SOURCE
- 2022-09-07T23:52:38.976587 maker:analyst-1: PROPOSED_LINE
- 2022-09-08T03:26:28.282990 checker:officer-2: APPROVED
- 2022-09-08T03:26:28.282990 system: HOLD_LINE_ADDED
- 2022-09-08T18:19:22.612665 system:ncrp: ANOTHER_SOURCE
- 2022-09-08T18:19:22.612665 maker:analyst-1: PROPOSED_LINE
- 2022-09-08T22:35:24.518427 checker:officer-2: APPROVED
- 2022-09-08T22:35:24.518427 system: HOLD_LINE_ADDED
- 2022-09-09T00:00:00 system:notices: REMINDER_SENT
- 2022-09-09T15:17:53.188769 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T03:53:04.353079 system:notices: CUSTOMER_NOTICE
- 2022-09-11T03:53:04.353079 officer-2: UNDER_DECISION->REFERRED
