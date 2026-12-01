# Referral package CASE000016

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0228` (student, opened 2022-08-10)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹486 of the ₹16,585 balance traced from complaint SIM-REQ000055 via 2 hops; confidence 0.85.
- Path: ACC-0523 -> ACC-0228.

## Complaints, trace paths and alerts
- SIM-REQ000055: victim `SIM-VIC002230` reported ₹8,684.12 (txn SIM-TXN002515, 2022-09-03 02:41:45.109526560)
- Path for SIM-REQ000055: ACC-0523 -> ACC-0228 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T02:41:45.109526560 | SIM-VIC002230 | ACC-0523 | ₹8,684.12 | IMPS | SIM-TXN002515 |
| 2022-09-04T00:25:40.475860276 | ACC-0523 | ACC-0228 | ₹16,197.66 | IMPS | SIM-TXN002518 |

## Hold ledger
- SIM-REQ000055: ₹485.82, placed 2022-09-04T05:02:26.627884, active

## Deadlines
- notice: 2022-09-04T09:02:26.627884
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T02:40:46.279771 system:ncrp: FLAGGED
- 2022-09-04T02:40:46.279771 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T05:02:26.627884 checker:officer-2: APPROVED
- 2022-09-04T05:02:26.627884 system: PROPOSED->HOLD_PLACED
- 2022-09-04T05:02:26.627884 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T05:02:26.627884 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
