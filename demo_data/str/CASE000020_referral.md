# Referral package CASE000020

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0200` (homemaker, opened 2022-08-16)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹10,485 of the ₹1.7L balance traced from complaint SIM-REQ000116 via 1 hop; confidence 1.00.
- Path: ACC-0200.

## Complaints, trace paths and alerts
- SIM-REQ000116: victim `SIM-VIC004497` reported ₹10,485.18 (txn SIM-TXN005164, 2022-09-04 03:22:25.918446511)
- Path for SIM-REQ000116: ACC-0200 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T03:22:25.918446511 | SIM-VIC004497 | ACC-0200 | ₹10,485.18 | NEFT | SIM-TXN005164 |

## Hold ledger
- SIM-REQ000116: ₹10,485.18, placed 2022-09-04T08:38:34.203137, active

## Deadlines
- notice: 2022-09-04T12:38:34.203137
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T07:07:32.949718 system:ncrp: FLAGGED
- 2022-09-04T07:07:32.949718 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T08:38:34.203137 checker:officer-2: APPROVED
- 2022-09-04T08:38:34.203137 system: PROPOSED->HOLD_PLACED
- 2022-09-04T08:38:34.203137 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T08:38:34.203137 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
