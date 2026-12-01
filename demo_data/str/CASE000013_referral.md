# Referral package CASE000013

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0641` (salaried, opened 2022-08-02)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹406 of the ₹42,822 balance traced from complaint SIM-REQ000024 via 1 hop; confidence 1.00.
- Path: ACC-0641.

## Complaints, trace paths and alerts
- SIM-REQ000024: victim `SIM-VIC001061` reported ₹5,623.14 (txn SIM-TXN001176, 2022-09-02 02:55:42.063070448)
- Path for SIM-REQ000024: ACC-0641 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T02:55:42.063070448 | SIM-VIC001061 | ACC-0641 | ₹5,623.14 | UPI | SIM-TXN001176 |

## Hold ledger
- SIM-REQ000024: ₹406.06, placed 2022-09-04T00:53:52.601979, active

## Deadlines
- notice: 2022-09-04T04:53:52.601979
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-03T21:42:51.688973 system:ncrp: FLAGGED
- 2022-09-03T21:42:51.688973 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T00:53:52.601979 checker:officer-2: APPROVED
- 2022-09-04T00:53:52.601979 checker:head-3: APPROVED
- 2022-09-04T00:53:52.601979 system: PROPOSED->HOLD_PLACED
- 2022-09-04T00:53:52.601979 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T00:53:52.601979 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
