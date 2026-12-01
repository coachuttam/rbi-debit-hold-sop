# Referral package CASE000019

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0112` (student, opened 2022-08-21)
- Flow: police; state: REFERRED; generated 2022-09-12T00:00:00

## Reasons
- ₹13,721 of the ₹5.1L balance traced from complaint SIM-REQ000018 via 1 hop; confidence 1.00.
- Path: ACC-0112.

## Complaints, trace paths and alerts
- SIM-REQ000018: victim `SIM-VIC000724` reported ₹13,720.67 (txn SIM-TXN000792, 2022-09-02 13:11:17.255066254)
- Path for SIM-REQ000018: ACC-0112 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T13:11:17.255066254 | SIM-VIC000724 | ACC-0112 | ₹13,720.67 | UPI | SIM-TXN000792 |

## Hold ledger
- SIM-REQ000018: ₹13,720.67, placed 2022-09-04T09:29:54.315828, active

## Deadlines
- notice: 2022-09-04T13:29:54.315828
- explanation: 2022-09-11T23:59:59.999999

## Customer explanation (customer's own words, unverified)
None received in time.

## Timeline (audit log)
- 2022-09-04T06:01:42.481082 system:ncrp: FLAGGED
- 2022-09-04T06:01:42.481082 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T09:29:54.315828 checker:officer-2: APPROVED
- 2022-09-04T09:29:54.315828 checker:head-3: APPROVED
- 2022-09-04T09:29:54.315828 system: PROPOSED->HOLD_PLACED
- 2022-09-04T09:29:54.315828 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T09:29:54.315828 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-12T00:00:00 system:timer: AWAITING_EXPLANATION->REFERRED
