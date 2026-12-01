# Referral package CASE000018

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0098` (student, opened 2019-05-18)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹156 of the ₹2,769 balance traced from complaint SIM-REQ000025 via 1 hop; confidence 1.00.
- Path: ACC-0098.
- ₹143 of the ₹2,769 balance traced from complaint SIM-REQ000026 via 1 hop; confidence 1.00.

## Complaints, trace paths and alerts
- SIM-REQ000025: victim `SIM-VIC001005` reported ₹30,177.92 (txn SIM-TXN001113, 2022-09-03 09:22:29.955022031)
- SIM-REQ000026: victim `SIM-VIC001010` reported ₹27,577.22 (txn SIM-TXN001118, 2022-09-03 09:00:42.559471939)
- Path for SIM-REQ000025: ACC-0098 (confidence 1.00)
- Path for SIM-REQ000026: ACC-0098 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T09:00:42.559471939 | SIM-VIC001010 | ACC-0098 | ₹27,577.22 | UPI | SIM-TXN001118 |
| 2022-09-03T09:22:29.955022031 | SIM-VIC001005 | ACC-0098 | ₹30,177.92 | UPI | SIM-TXN001113 |

## Hold ledger
- SIM-REQ000025: ₹156.15, placed 2022-09-04T07:15:51.398563, active
- SIM-REQ000026: ₹142.69, placed 2022-09-05T10:23:52.401545, active

## Deadlines
- notice: 2022-09-04T11:15:51.398563
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T05:50:31.400782 system:ncrp: FLAGGED
- 2022-09-04T05:50:31.400782 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T07:15:51.398563 checker:officer-2: APPROVED
- 2022-09-04T07:15:51.398563 system: PROPOSED->HOLD_PLACED
- 2022-09-04T07:15:51.398563 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T07:15:51.398563 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-05T04:45:36.275627 system:ncrp: ANOTHER_SOURCE
- 2022-09-05T04:45:36.275627 maker:analyst-1: PROPOSED_LINE
- 2022-09-05T10:23:52.401545 checker:officer-2: APPROVED
- 2022-09-05T10:23:52.401545 system: HOLD_LINE_ADDED
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
