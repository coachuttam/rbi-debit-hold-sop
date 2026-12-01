# Referral package CASE000017

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0185` (homemaker, opened 2017-09-24)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹30,022 of the ₹6.2L balance traced from complaint SIM-REQ000025 via 2 hops; confidence 0.85.
- Path: ACC-0098 -> ACC-0185.
- ₹27,435 of the ₹7.7L balance traced from complaint SIM-REQ000026 via 2 hops; confidence 0.85.

## Complaints, trace paths and alerts
- SIM-REQ000025: victim `SIM-VIC001005` reported ₹30,177.92 (txn SIM-TXN001113, 2022-09-03 09:22:29.955022031)
- SIM-REQ000026: victim `SIM-VIC001010` reported ₹27,577.22 (txn SIM-TXN001118, 2022-09-03 09:00:42.559471939)
- Path for SIM-REQ000025: ACC-0098 -> ACC-0185 (confidence 0.85)
- Path for SIM-REQ000026: ACC-0098 -> ACC-0185 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T09:00:42.559471939 | SIM-VIC001010 | ACC-0098 | ₹27,577.22 | UPI | SIM-TXN001118 |
| 2022-09-03T09:22:29.955022031 | SIM-VIC001005 | ACC-0098 | ₹30,177.92 | UPI | SIM-TXN001113 |
| 2022-09-03T15:10:23.433333884 | ACC-0098 | ACC-0185 | ₹532,324.23 | UPI | SIM-TXN001130 |

## Hold ledger
- SIM-REQ000025: ₹30,021.77, placed 2022-09-04T09:58:42.959915, active
- SIM-REQ000026: ₹27,434.53, placed 2022-09-05T09:27:17.987697, active

## Deadlines
- notice: 2022-09-04T13:58:42.959915
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T05:50:31.400782 system:ncrp: FLAGGED
- 2022-09-04T05:50:31.400782 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T09:58:42.959915 checker:officer-2: APPROVED
- 2022-09-04T09:58:42.959915 system: PROPOSED->HOLD_PLACED
- 2022-09-04T09:58:42.959915 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T09:58:42.959915 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-05T04:45:36.275627 system:ncrp: ANOTHER_SOURCE
- 2022-09-05T04:45:36.275627 maker:analyst-1: PROPOSED_LINE
- 2022-09-05T09:27:17.987697 checker:officer-2: APPROVED
- 2022-09-05T09:27:17.987697 system: HOLD_LINE_ADDED
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
