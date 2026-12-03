# Referral package CASE000014

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0122` (student, opened 2022-08-05)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹12,289 of the ₹1.4L balance traced from complaint SIM-REQ000100 via 1 hop; confidence 1.00.
- Path: ACC-0122.
- ₹1,826 of the ₹13,211 balance traced from complaint SIM-REQ000098 via 1 hop; confidence 1.00.

## Complaints, trace paths and alerts
- SIM-REQ000100: victim `SIM-VIC003788` reported ₹12,289.40 (txn SIM-TXN004327, 2022-09-03 13:50:04.855116690)
- SIM-REQ000098: victim `SIM-VIC003785` reported ₹41,635.19 (txn SIM-TXN004324, 2022-09-04 13:07:45.334875124)
- Path for SIM-REQ000100: ACC-0122 (confidence 1.00)
- Path for SIM-REQ000098: ACC-0122 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T13:50:04.855116690 | SIM-VIC003788 | ACC-0122 | ₹12,289.40 | UPI | SIM-TXN004327 |
| 2022-09-04T13:07:45.334875124 | SIM-VIC003785 | ACC-0122 | ₹41,635.19 | UPI | SIM-TXN004324 |

## Hold ledger
- SIM-REQ000100: ₹12,289.40, placed 2022-09-04T03:09:22.998591, active
- SIM-REQ000098: ₹921.21, placed 2022-09-06T21:05:50.738550, active

## Deadlines
- notice: 2022-09-04T07:09:22.998591
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T00:13:08.387768 system:ncrp: FLAGGED
- 2022-09-04T00:13:08.387768 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T03:09:22.998591 checker:officer-2: APPROVED
- 2022-09-04T03:09:22.998591 system: PROPOSED->HOLD_PLACED
- 2022-09-04T03:09:22.998591 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T03:09:22.998591 system:notices: CUSTOMER_NOTICE
- 2022-09-04T03:09:22.998591 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T15:35:02.981959 system:ncrp: ANOTHER_SOURCE
- 2022-09-06T15:35:02.981959 maker:analyst-1: PROPOSED_LINE
- 2022-09-06T21:05:50.738550 checker:officer-2: APPROVED
- 2022-09-06T21:05:50.738550 system: HOLD_LINE_ADDED
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
