# Referral package CASE000004

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0454` (salaried, opened 2022-08-05)
- Flow: police; state: REFERRED; generated 2022-09-10T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹10,120 of the ₹4.4L balance traced from complaint SIM-REQ000053 via 1 hop; confidence 1.00.
- Path: ACC-0454.

## Complaints, trace paths and alerts
- SIM-REQ000053: victim `SIM-VIC002285` reported ₹10,120.19 (txn SIM-TXN002584, 2022-09-01 21:12:03.174685506)
- Path for SIM-REQ000053: ACC-0454 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-01T21:12:03.174685506 | SIM-VIC002285 | ACC-0454 | ₹10,120.19 | NEFT | SIM-TXN002584 |

## Hold ledger
- SIM-REQ000053: ₹10,120.19, placed 2022-09-02T21:05:25.262809, active

## Deadlines
- notice: 2022-09-03T01:05:25.262809
- explanation: 2022-09-09T23:59:59.999999
- no_response_referral: 2022-09-09T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-02T15:27:23.493010 system:ncrp: FLAGGED
- 2022-09-02T15:27:23.493010 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T21:05:25.262809 checker:officer-2: APPROVED
- 2022-09-02T21:05:25.262809 system: PROPOSED->HOLD_PLACED
- 2022-09-02T21:05:25.262809 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T21:05:25.262809 system:notices: CUSTOMER_NOTICE
- 2022-09-02T21:05:25.262809 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
