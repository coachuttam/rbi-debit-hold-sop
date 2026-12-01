# Referral package CASE000031

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0620` (salaried, opened 2022-08-14)
- Flow: police; state: REFERRED; generated 2022-09-11T08:56:42.156105

## Reasons
- ₹48,996 of the ₹4.8L balance traced from complaint SIM-REQ000069 via 1 hop; confidence 1.00.
- Path: ACC-0620.

## Complaints, trace paths and alerts
- SIM-REQ000069: victim `SIM-VIC002764` reported ₹48,996.38 (txn SIM-TXN003134, 2022-09-04 18:21:38.122598075)
- Path for SIM-REQ000069: ACC-0620 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T18:21:38.122598075 | SIM-VIC002764 | ACC-0620 | ₹48,996.38 | NEFT | SIM-TXN003134 |

## Hold ledger
- SIM-REQ000069: ₹48,996.38, placed 2022-09-05T08:56:31.191260, active

## Deadlines
- notice: 2022-09-05T12:56:31.191260
- explanation: 2022-09-12T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-05T03:55:16.949789 system:ncrp: FLAGGED
- 2022-09-05T03:55:16.949789 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T08:56:31.191260 checker:officer-2: APPROVED
- 2022-09-05T08:56:31.191260 system: PROPOSED->HOLD_PLACED
- 2022-09-05T08:56:31.191260 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T08:56:31.191260 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T23:19:07.358428 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T08:56:42.156105 officer-2: UNDER_DECISION->REFERRED
