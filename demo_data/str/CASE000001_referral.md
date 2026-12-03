# Referral package CASE000001

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0214` (homemaker, opened 2019-09-18)
- Flow: police; state: REFERRED; generated 2022-09-10T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹7,226 of the ₹6.1L balance traced from complaint SIM-REQ000004 via 1 hop; confidence 1.00.
- Path: ACC-0214.

## Complaints, trace paths and alerts
- SIM-REQ000004: victim `SIM-VIC000170` reported ₹7,225.66 (txn SIM-TXN000200, 2022-09-01 19:08:14.098694552)
- Path for SIM-REQ000004: ACC-0214 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-01T19:08:14.098694552 | SIM-VIC000170 | ACC-0214 | ₹7,225.66 | NEFT | SIM-TXN000200 |

## Hold ledger
- SIM-REQ000004: ₹7,225.66, placed 2022-09-02T17:44:32.352281, active

## Deadlines
- notice: 2022-09-02T21:44:32.352281
- explanation: 2022-09-09T23:59:59.999999
- no_response_referral: 2022-09-09T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-02T12:26:57.589723 system:ncrp: FLAGGED
- 2022-09-02T12:26:57.589723 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T17:44:32.352281 checker:officer-2: APPROVED
- 2022-09-02T17:44:32.352281 system: PROPOSED->HOLD_PLACED
- 2022-09-02T17:44:32.352281 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T17:44:32.352281 system:notices: CUSTOMER_NOTICE
- 2022-09-02T17:44:32.352281 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
