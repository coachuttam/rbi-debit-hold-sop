# Referral package CASE000011

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0329` (homemaker, opened 2022-08-02)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹1,876 of the ₹2.0L balance traced from complaint SIM-REQ000024 via 2 hops; confidence 0.85.
- Path: ACC-0641 -> ACC-0329.
- Mule risk score 1.00 from the detection model.
- Credits of 876,732 in the last 14 days are 175.3 times the declared monthly income (5,000) for a homemaker.

## Complaints, trace paths and alerts
- SIM-REQ000024: victim `SIM-VIC001061` reported ₹5,623.14 (txn SIM-TXN001176, 2022-09-02 02:55:42.063070448)
- Path for SIM-REQ000024: ACC-0641 -> ACC-0329 (confidence 0.85)
- Alert ALERT-ACC-0329: score 1.00 on 2022-09-11 00:00:00

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T02:55:42.063070448 | SIM-VIC001061 | ACC-0641 | ₹5,623.14 | UPI | SIM-TXN001176 |
| 2022-09-03T13:09:54.311233533 | ACC-0641 | ACC-0329 | ₹197,798.12 | UPI | SIM-TXN001185 |
| 2022-09-10T01:54:39.493858923 | ACC-0441 | ACC-0329 | ₹441,100.25 | NEFT | SIM-TXN001108 |

## Hold ledger
- SIM-REQ000024: ₹1,875.62, placed 2022-09-04T01:53:16.618733, active
- ALERT-ACC-0329: ₹144,857.34, placed 2022-09-11T12:26:46.773435, active

## Deadlines
- notice: 2022-09-04T05:53:16.618733
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-03T21:42:51.688973 system:ncrp: FLAGGED
- 2022-09-03T21:42:51.688973 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T01:53:16.618733 checker:officer-2: APPROVED
- 2022-09-04T01:53:16.618733 system: PROPOSED->HOLD_PLACED
- 2022-09-04T01:53:16.618733 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T01:53:16.618733 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-11T09:00:00 system:detection: ANOTHER_SOURCE
- 2022-09-11T09:00:00 maker:analyst-1: PROPOSED_LINE
- 2022-09-11T12:26:46.773435 checker:officer-2: APPROVED
- 2022-09-11T12:26:46.773435 system: HOLD_LINE_ADDED
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
