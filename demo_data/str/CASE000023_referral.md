# Referral package CASE000023

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0438` (student, opened 2022-08-19)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹14,587 of the ₹3.6L balance traced from complaint SIM-REQ000080 via 2 hops; confidence 0.85.
- Path: ACC-0178 -> ACC-0438.

## Complaints, trace paths and alerts
- SIM-REQ000080: victim `SIM-VIC003037` reported ₹21,558.35 (txn SIM-TXN003453, 2022-09-03 18:37:35.862027256)
- Path for SIM-REQ000080: ACC-0178 -> ACC-0438 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T18:37:35.862027256 | SIM-VIC003037 | ACC-0178 | ₹21,558.35 | UPI | SIM-TXN003453 |
| 2022-09-04T13:45:02.988801419 | ACC-0178 | ACC-0438 | ₹356,970.56 | UPI | SIM-TXN003456 |

## Hold ledger
- SIM-REQ000080: ₹14,587.43, placed 2022-09-04T22:02:43.582770, active

## Deadlines
- notice: 2022-09-05T02:02:43.582770
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T19:38:21.374661 system:ncrp: FLAGGED
- 2022-09-04T19:38:21.374661 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T22:02:43.582770 checker:officer-2: APPROVED
- 2022-09-04T22:02:43.582770 system: PROPOSED->HOLD_PLACED
- 2022-09-04T22:02:43.582770 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T22:02:43.582770 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
