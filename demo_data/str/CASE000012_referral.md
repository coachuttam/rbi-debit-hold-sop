# Referral package CASE000012

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0496` (student, opened 2022-08-11)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹1,020 of the ₹1.1L balance traced from complaint SIM-REQ000024 via 2 hops; confidence 0.85.
- Path: ACC-0075 -> ACC-0496.

## Complaints, trace paths and alerts
- SIM-REQ000024: victim `SIM-VIC001061` reported ₹5,623.14 (txn SIM-TXN001176, 2022-09-02 02:55:42.063070448)
- Path for SIM-REQ000024: ACC-0075 -> ACC-0496 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T02:55:42.063070448 | SIM-VIC001061 | ACC-0075 | ₹5,623.14 | UPI | SIM-TXN001176 |
| 2022-09-03T13:08:47.926785297 | ACC-0075 | ACC-0496 | ₹107,598.37 | UPI | SIM-TXN001184 |

## Hold ledger
- SIM-REQ000024: ₹1,020.30, placed 2022-09-04T01:05:34.377645, active

## Deadlines
- notice: 2022-09-04T05:05:34.377645
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-03T21:42:51.688973 system:ncrp: FLAGGED
- 2022-09-03T21:42:51.688973 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T01:05:34.377645 checker:officer-2: APPROVED
- 2022-09-04T01:05:34.377645 system: PROPOSED->HOLD_PLACED
- 2022-09-04T01:05:34.377645 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T01:05:34.377645 system:notices: CUSTOMER_NOTICE
- 2022-09-04T01:05:34.377645 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
