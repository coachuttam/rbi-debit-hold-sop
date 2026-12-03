# Referral package CASE000016

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0225` (student, opened 2022-08-10)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹486 of the ₹16,585 balance traced from complaint SIM-REQ000055 via 2 hops; confidence 0.85.
- Path: ACC-0522 -> ACC-0225.

## Complaints, trace paths and alerts
- SIM-REQ000055: victim `SIM-VIC002230` reported ₹8,684.12 (txn SIM-TXN002515, 2022-09-03 02:41:45.109526560)
- Path for SIM-REQ000055: ACC-0522 -> ACC-0225 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T02:41:45.109526560 | SIM-VIC002230 | ACC-0522 | ₹8,684.12 | IMPS | SIM-TXN002515 |
| 2022-09-04T00:25:40.475860276 | ACC-0522 | ACC-0225 | ₹16,197.66 | IMPS | SIM-TXN002518 |

## Hold ledger
- SIM-REQ000055: ₹485.82, placed 2022-09-04T06:31:23.621298, active

## Deadlines
- notice: 2022-09-04T10:31:23.621298
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T02:40:46.279771 system:ncrp: FLAGGED
- 2022-09-04T02:40:46.279771 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T06:31:23.621298 checker:officer-2: APPROVED
- 2022-09-04T06:31:23.621298 system: PROPOSED->HOLD_PLACED
- 2022-09-04T06:31:23.621298 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T06:31:23.621298 system:notices: CUSTOMER_NOTICE
- 2022-09-04T06:31:23.621298 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
