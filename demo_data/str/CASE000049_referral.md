# Referral package CASE000049

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0445` (homemaker, opened 2022-08-21)
- Flow: police; state: REFERRED; generated 2022-09-11T00:46:08.120778
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹29,193 of the ₹6.1L balance traced from complaint SIM-REQ000123 via 1 hop; confidence 1.00.
- Path: ACC-0445.

## Complaints, trace paths and alerts
- SIM-REQ000123: victim `SIM-VIC004732` reported ₹29,193.27 (txn SIM-TXN005428, 2022-09-05 12:02:29.067366429)
- Path for SIM-REQ000123: ACC-0445 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-05T12:02:29.067366429 | SIM-VIC004732 | ACC-0445 | ₹29,193.27 | NEFT | SIM-TXN005428 |

## Hold ledger
- SIM-REQ000123: ₹29,193.27, placed 2022-09-05T22:14:05.200659, active

## Deadlines
- notice: 2022-09-06T02:14:05.200659
- explanation: 2022-09-12T23:59:59.999999
- no_response_referral: 2022-09-12T23:59:59.999999
- decision: 2022-09-16T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-05T20:01:47.730309 system:ncrp: FLAGGED
- 2022-09-05T20:01:47.730309 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T22:14:05.200659 checker:officer-2: APPROVED
- 2022-09-05T22:14:05.200659 system: PROPOSED->HOLD_PLACED
- 2022-09-05T22:14:05.200659 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T22:14:05.200659 system:notices: CUSTOMER_NOTICE
- 2022-09-05T22:14:05.200659 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-09T00:00:00 system:notices: REMINDER_SENT
- 2022-09-09T10:25:44.412337 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T00:46:08.120778 system:notices: CUSTOMER_NOTICE
- 2022-09-11T00:46:08.120778 officer-2: UNDER_DECISION->REFERRED
