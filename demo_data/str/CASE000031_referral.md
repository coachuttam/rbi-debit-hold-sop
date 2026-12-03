# Referral package CASE000031

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0589` (salaried, opened 2022-08-14)
- Flow: police; state: REFERRED; generated 2022-09-08T16:59:40.413479
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹48,996 of the ₹4.8L balance traced from complaint SIM-REQ000069 via 1 hop; confidence 1.00.
- Path: ACC-0589.

## Complaints, trace paths and alerts
- SIM-REQ000069: victim `SIM-VIC002764` reported ₹48,996.38 (txn SIM-TXN003134, 2022-09-04 18:21:38.122598075)
- Path for SIM-REQ000069: ACC-0589 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T18:21:38.122598075 | SIM-VIC002764 | ACC-0589 | ₹48,996.38 | NEFT | SIM-TXN003134 |

## Hold ledger
- SIM-REQ000069: ₹48,996.38, placed 2022-09-05T08:10:14.188617, active

## Deadlines
- notice: 2022-09-05T12:10:14.188617
- explanation: 2022-09-12T23:59:59.999999
- no_response_referral: 2022-09-12T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-05T03:55:16.949789 system:ncrp: FLAGGED
- 2022-09-05T03:55:16.949789 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T08:10:14.188617 checker:officer-2: APPROVED
- 2022-09-05T08:10:14.188617 system: PROPOSED->HOLD_PLACED
- 2022-09-05T08:10:14.188617 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T08:10:14.188617 system:notices: CUSTOMER_NOTICE
- 2022-09-05T08:10:14.188617 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T18:40:04.242032 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-08T16:59:40.413479 system:notices: CUSTOMER_NOTICE
- 2022-09-08T16:59:40.413479 officer-2: UNDER_DECISION->REFERRED
