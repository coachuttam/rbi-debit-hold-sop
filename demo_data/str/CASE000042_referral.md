# Referral package CASE000042

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0597` (student, opened 2022-08-22)
- Flow: police; state: REFERRED; generated 2022-09-11T14:59:37.384678

## Reasons
- ₹14,033 of the ₹2.9L balance traced from complaint SIM-REQ000104 via 2 hops; confidence 0.85.
- Path: ACC-0030 -> ACC-0597.

## Complaints, trace paths and alerts
- SIM-REQ000104: victim `SIM-VIC003930` reported ₹29,834.99 (txn SIM-TXN004489, 2022-09-03 15:29:45.093069542)
- Path for SIM-REQ000104: ACC-0030 -> ACC-0597 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T15:29:45.093069542 | SIM-VIC003930 | ACC-0030 | ₹29,834.99 | NEFT | SIM-TXN004489 |
| 2022-09-04T04:18:29.359775119 | ACC-0030 | ACC-0597 | ₹168,690.56 | NEFT | SIM-TXN004499 |

## Hold ledger
- SIM-REQ000104: ₹14,032.65, placed 2022-09-05T16:42:47.966141, active

## Deadlines
- notice: 2022-09-05T20:42:47.966141
- explanation: 2022-09-12T23:59:59.999999
- decision: 2022-09-17T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-05T12:51:25.778410 system:ncrp: FLAGGED
- 2022-09-05T12:51:25.778410 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T16:42:47.966141 checker:officer-2: APPROVED
- 2022-09-05T16:42:47.966141 system: PROPOSED->HOLD_PLACED
- 2022-09-05T16:42:47.966141 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T16:42:47.966141 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-09T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T02:40:39.234537 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T14:59:37.384678 officer-2: UNDER_DECISION->REFERRED
