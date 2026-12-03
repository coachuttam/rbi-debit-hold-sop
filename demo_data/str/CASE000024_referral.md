# Referral package CASE000024

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0337` (homemaker, opened 2022-08-08)
- Flow: police; state: REFERRED; generated 2022-09-11T06:31:00.488411
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹5,675 of the ₹1.4L balance traced from complaint SIM-REQ000080 via 2 hops; confidence 0.85.
- Path: ACC-0094 -> ACC-0337.

## Complaints, trace paths and alerts
- SIM-REQ000080: victim `SIM-VIC003037` reported ₹21,558.35 (txn SIM-TXN003453, 2022-09-03 18:37:35.862027256)
- Path for SIM-REQ000080: ACC-0094 -> ACC-0337 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T18:37:35.862027256 | SIM-VIC003037 | ACC-0094 | ₹21,558.35 | UPI | SIM-TXN003453 |
| 2022-09-04T14:25:45.489428641 | ACC-0094 | ACC-0337 | ₹138,862.71 | UPI | SIM-TXN003455 |

## Hold ledger
- SIM-REQ000080: ₹5,674.56, placed 2022-09-04T23:08:40.180613, active

## Deadlines
- notice: 2022-09-05T03:08:40.180613
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999
- decision: 2022-09-14T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-04T19:38:21.374661 system:ncrp: FLAGGED
- 2022-09-04T19:38:21.374661 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T23:08:40.180613 checker:officer-2: APPROVED
- 2022-09-04T23:08:40.180613 system: PROPOSED->HOLD_PLACED
- 2022-09-04T23:08:40.180613 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T23:08:40.180613 system:notices: CUSTOMER_NOTICE
- 2022-09-04T23:08:40.180613 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T14:36:39.843613 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T06:31:00.488411 system:notices: CUSTOMER_NOTICE
- 2022-09-11T06:31:00.488411 officer-2: UNDER_DECISION->REFERRED
