# Referral package CASE000002

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0373` (salaried, opened 2022-08-07)
- Flow: police; state: REFERRED; generated 2022-09-10T07:30:13.786480

## Reasons
- ₹22,210 of the ₹7.5L balance traced from complaint SIM-REQ000021 via 1 hop; confidence 1.00.
- Path: ACC-0373.

## Complaints, trace paths and alerts
- SIM-REQ000021: victim `SIM-VIC000888` reported ₹22,210.17 (txn SIM-TXN000978, 2022-09-02 07:18:23.546347134)
- Path for SIM-REQ000021: ACC-0373 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T07:18:23.546347134 | SIM-VIC000888 | ACC-0373 | ₹22,210.17 | IMPS | SIM-TXN000978 |

## Hold ledger
- SIM-REQ000021: ₹22,210.17, placed 2022-09-02T19:59:09.816538, active

## Deadlines
- notice: 2022-09-02T23:59:09.816538
- explanation: 2022-09-09T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-02T14:06:28.614209 system:ncrp: FLAGGED
- 2022-09-02T14:06:28.614209 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T19:59:09.816538 checker:officer-2: APPROVED
- 2022-09-02T19:59:09.816538 system: PROPOSED->HOLD_PLACED
- 2022-09-02T19:59:09.816538 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T19:59:09.816538 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-06T23:08:23.752630 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-10T07:30:13.786480 officer-2: UNDER_DECISION->REFERRED
