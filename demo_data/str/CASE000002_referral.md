# Referral package CASE000002

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0425` (salaried, opened 2022-08-07)
- Flow: police; state: REFERRED; generated 2022-09-10T00:00:00
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹22,210 of the ₹7.5L balance traced from complaint SIM-REQ000021 via 1 hop; confidence 1.00.
- Path: ACC-0425.

## Complaints, trace paths and alerts
- SIM-REQ000021: victim `SIM-VIC000888` reported ₹22,210.17 (txn SIM-TXN000978, 2022-09-02 07:18:23.546347134)
- Path for SIM-REQ000021: ACC-0425 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T07:18:23.546347134 | SIM-VIC000888 | ACC-0425 | ₹22,210.17 | IMPS | SIM-TXN000978 |

## Hold ledger
- SIM-REQ000021: ₹22,210.17, placed 2022-09-02T19:59:09.816538, active

## Deadlines
- notice: 2022-09-02T23:59:09.816538
- explanation: 2022-09-09T23:59:59.999999
- no_response_referral: 2022-09-09T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-02T14:06:28.614209 system:ncrp: FLAGGED
- 2022-09-02T14:06:28.614209 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T19:59:09.816538 checker:officer-2: APPROVED
- 2022-09-02T19:59:09.816538 system: PROPOSED->HOLD_PLACED
- 2022-09-02T19:59:09.816538 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T19:59:09.816538 system:notices: CUSTOMER_NOTICE
- 2022-09-02T19:59:09.816538 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
