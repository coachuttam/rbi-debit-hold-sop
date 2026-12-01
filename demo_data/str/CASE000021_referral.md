# Referral package CASE000021

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0423` (homemaker, opened 2020-07-03)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹40,239 of the ₹5.1L balance traced from complaint SIM-REQ000115 via 1 hop; confidence 1.00.
- Path: ACC-0423.

## Complaints, trace paths and alerts
- SIM-REQ000115: victim `SIM-VIC004424` reported ₹40,239.43 (txn SIM-TXN005077, 2022-09-04 00:59:37.688078866)
- Path for SIM-REQ000115: ACC-0423 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T00:59:37.688078866 | SIM-VIC004424 | ACC-0423 | ₹40,239.43 | IMPS | SIM-TXN005077 |

## Hold ledger
- SIM-REQ000115: ₹40,239.43, placed 2022-09-04T13:50:04.333563, active

## Deadlines
- notice: 2022-09-04T17:50:04.333563
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T10:13:52.230319 system:ncrp: FLAGGED
- 2022-09-04T10:13:52.230319 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T13:50:04.333563 checker:officer-2: APPROVED
- 2022-09-04T13:50:04.333563 system: PROPOSED->HOLD_PLACED
- 2022-09-04T13:50:04.333563 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T13:50:04.333563 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
