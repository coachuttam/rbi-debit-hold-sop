# Referral package CASE000010

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0521` (student, opened 2022-08-16)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹2,321 of the ₹2.5L balance traced from complaint SIM-REQ000024 via 2 hops; confidence 0.85.
- Path: ACC-0641 -> ACC-0521.

## Complaints, trace paths and alerts
- SIM-REQ000024: victim `SIM-VIC001061` reported ₹5,623.14 (txn SIM-TXN001176, 2022-09-02 02:55:42.063070448)
- Path for SIM-REQ000024: ACC-0641 -> ACC-0521 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T02:55:42.063070448 | SIM-VIC001061 | ACC-0641 | ₹5,623.14 | UPI | SIM-TXN001176 |
| 2022-09-03T13:21:32.041262852 | ACC-0641 | ACC-0521 | ₹244,781.77 | UPI | SIM-TXN001186 |

## Hold ledger
- SIM-REQ000024: ₹2,321.15, placed 2022-09-04T01:32:25.938890, active

## Deadlines
- notice: 2022-09-04T05:32:25.938890
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-03T21:42:51.688973 system:ncrp: FLAGGED
- 2022-09-03T21:42:51.688973 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T01:32:25.938890 checker:officer-2: APPROVED
- 2022-09-04T01:32:25.938890 system: PROPOSED->HOLD_PLACED
- 2022-09-04T01:32:25.938890 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T01:32:25.938890 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
