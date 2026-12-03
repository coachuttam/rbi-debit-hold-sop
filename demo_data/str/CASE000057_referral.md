# Referral package CASE000057

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0478` (student, opened 2022-08-20)
- Flow: police; state: REFERRED; generated 2022-09-08T12:49:25.612926
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹28,600 of the ₹2.0L balance traced from complaint SIM-REQ000117 via 2 hops; confidence 0.85.
- Path: ACC-0508 -> ACC-0478.

## Complaints, trace paths and alerts
- SIM-REQ000117: victim `SIM-VIC004518` reported ₹37,086.80 (txn SIM-TXN005186, 2022-09-03 17:27:07.870647707)
- Path for SIM-REQ000117: ACC-0508 -> ACC-0478 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T17:27:07.870647707 | SIM-VIC004518 | ACC-0508 | ₹37,086.80 | UPI | SIM-TXN005186 |
| 2022-09-04T17:01:03.711503867 | ACC-0508 | ACC-0478 | ₹170,711.96 | UPI | SIM-TXN005189 |

## Hold ledger
- SIM-REQ000117: ₹28,600.34, placed 2022-09-06T02:44:27.116687, active

## Deadlines
- notice: 2022-09-06T06:44:27.116687
- explanation: 2022-09-13T23:59:59.999999
- no_response_referral: 2022-09-13T23:59:59.999999
- decision: 2022-09-14T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-06T01:07:19.548221 system:ncrp: FLAGGED
- 2022-09-06T01:07:19.548221 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-06T02:44:27.116687 checker:officer-2: APPROVED
- 2022-09-06T02:44:27.116687 system: PROPOSED->HOLD_PLACED
- 2022-09-06T02:44:27.116687 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-06T02:44:27.116687 system:notices: CUSTOMER_NOTICE
- 2022-09-06T02:44:27.116687 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T03:41:40.522338 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-08T12:49:25.612926 system:notices: CUSTOMER_NOTICE
- 2022-09-08T12:49:25.612926 officer-2: UNDER_DECISION->REFERRED
