# Referral package CASE000029

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0274` (student, opened 2022-08-13)
- Flow: police; state: REFERRED; generated 2022-09-11T01:48:49.108070
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹10,380 of the ₹10.6L balance traced from complaint SIM-REQ000060 via 2 hops; confidence 0.85.
- Path: ACC-0485 -> ACC-0274.

## Complaints, trace paths and alerts
- SIM-REQ000060: victim `SIM-VIC002497` reported ₹10,889.53 (txn SIM-TXN002821, 2022-09-02 06:03:38.937782896)
- Path for SIM-REQ000060: ACC-0485 -> ACC-0274 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T06:03:38.937782896 | SIM-VIC002497 | ACC-0485 | ₹10,889.53 | UPI | SIM-TXN002821 |
| 2022-09-03T03:10:57.652940214 | ACC-0485 | ACC-0274 | ₹479,024.45 | UPI | SIM-TXN002825 |

## Hold ledger
- SIM-REQ000060: ₹10,379.61, placed 2022-09-05T09:06:58.364382, active

## Deadlines
- notice: 2022-09-05T13:06:58.364382
- explanation: 2022-09-12T23:59:59.999999
- no_response_referral: 2022-09-12T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-05T03:49:59.307268 system:ncrp: FLAGGED
- 2022-09-05T03:49:59.307268 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T09:06:58.364382 checker:officer-2: APPROVED
- 2022-09-05T09:06:58.364382 system: PROPOSED->HOLD_PLACED
- 2022-09-05T09:06:58.364382 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T09:06:58.364382 system:notices: CUSTOMER_NOTICE
- 2022-09-05T09:06:58.364382 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T13:48:47.400034 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T01:48:49.108070 system:notices: CUSTOMER_NOTICE
- 2022-09-11T01:48:49.108070 officer-2: UNDER_DECISION->REFERRED
