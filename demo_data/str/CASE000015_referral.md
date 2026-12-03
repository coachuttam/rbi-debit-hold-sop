# Referral package CASE000015

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0127` (student, opened 2022-08-06)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹40,583 of the ₹1.5L balance traced from complaint SIM-REQ000005 via 1 hop; confidence 1.00.
- Path: ACC-0127.

## Complaints, trace paths and alerts
- SIM-REQ000005: victim `SIM-VIC000153` reported ₹40,583.21 (txn SIM-TXN000181, 2022-09-03 05:01:17.288865565)
- Path for SIM-REQ000005: ACC-0127 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T05:01:17.288865565 | SIM-VIC000153 | ACC-0127 | ₹40,583.21 | IMPS | SIM-TXN000181 |

## Hold ledger
- SIM-REQ000005: ₹40,583.21, placed 2022-09-04T07:34:23.617264, active

## Deadlines
- notice: 2022-09-04T11:34:23.617264
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T02:38:18.978469 system:ncrp: FLAGGED
- 2022-09-04T02:38:18.978469 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T07:34:23.617264 checker:officer-2: APPROVED
- 2022-09-04T07:34:23.617264 checker:head-3: APPROVED
- 2022-09-04T07:34:23.617264 system: PROPOSED->HOLD_PLACED
- 2022-09-04T07:34:23.617264 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T07:34:23.617264 system:notices: CUSTOMER_NOTICE
- 2022-09-04T07:34:23.617264 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
