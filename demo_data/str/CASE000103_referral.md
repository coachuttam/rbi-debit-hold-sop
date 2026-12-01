# Referral package CASE000103

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0416` (homemaker, opened 2022-08-08)
- Flow: police; state: REFERRED; generated 2022-09-11T07:32:38.305801

## Reasons
- ₹6,799 of the ₹4.7L balance traced from complaint SIM-REQ000109 via 2 hops; confidence 0.85.
- Path: ACC-0365 -> ACC-0416.

## Complaints, trace paths and alerts
- SIM-REQ000109: victim `SIM-VIC004222` reported ₹29,948.42 (txn SIM-TXN004831, 2022-09-06 05:44:35.902729626)
- Path for SIM-REQ000109: ACC-0365 -> ACC-0416 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-06T05:44:35.902729626 | SIM-VIC004222 | ACC-0365 | ₹29,948.42 | UPI | SIM-TXN004831 |
| 2022-09-06T07:53:02.579865225 | ACC-0365 | ACC-0416 | ₹1,304,801.60 | UPI | SIM-TXN004846 |

## Hold ledger
- SIM-REQ000109: ₹6,799.00, placed 2022-09-07T14:55:19.730180, active

## Deadlines
- notice: 2022-09-07T18:55:19.730180
- explanation: 2022-09-14T23:59:59.999999
- decision: 2022-09-15T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-07T12:12:20.465857 system:ncrp: FLAGGED
- 2022-09-07T12:12:20.465857 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-07T14:55:19.730180 checker:officer-2: APPROVED
- 2022-09-07T14:55:19.730180 system: PROPOSED->HOLD_PLACED
- 2022-09-07T14:55:19.730180 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-07T14:55:19.730180 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T23:47:42.833134 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T07:32:38.305801 officer-2: UNDER_DECISION->REFERRED
