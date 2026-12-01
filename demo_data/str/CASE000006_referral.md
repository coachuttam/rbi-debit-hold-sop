# Referral package CASE000006

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0018` (student, opened 2022-08-22)
- Flow: police; state: REFERRED; generated 2022-09-11T10:09:36.551803

## Reasons
- ₹29,822 of the ₹2.7L balance traced from complaint SIM-REQ000051 via 1 hop; confidence 1.00.
- Path: ACC-0018.

## Complaints, trace paths and alerts
- SIM-REQ000051: victim `SIM-VIC002024` reported ₹29,821.56 (txn SIM-TXN002251, 2022-09-02 14:46:27.047015528)
- Path for SIM-REQ000051: ACC-0018 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T14:46:27.047015528 | SIM-VIC002024 | ACC-0018 | ₹29,821.56 | NEFT | SIM-TXN002251 |

## Hold ledger
- SIM-REQ000051: ₹29,821.56, placed 2022-09-03T21:14:32.605818, active

## Deadlines
- notice: 2022-09-04T01:14:32.605818
- explanation: 2022-09-10T23:59:59.999999
- decision: 2022-09-15T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-03T18:03:23.871278 system:ncrp: FLAGGED
- 2022-09-03T18:03:23.871278 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-03T21:14:32.605818 checker:officer-2: APPROVED
- 2022-09-03T21:14:32.605818 system: PROPOSED->HOLD_PLACED
- 2022-09-03T21:14:32.605818 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-03T21:14:32.605818 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T07:18:16.449570 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T10:09:36.551803 officer-2: UNDER_DECISION->REFERRED
