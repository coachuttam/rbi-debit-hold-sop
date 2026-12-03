# Referral package CASE000019

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0490` (student, opened 2022-08-21)
- Flow: police; state: REFERRED; generated 2022-09-11T04:28:45.622597
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹13,721 of the ₹5.1L balance traced from complaint SIM-REQ000018 via 1 hop; confidence 1.00.
- Path: ACC-0490.

## Complaints, trace paths and alerts
- SIM-REQ000018: victim `SIM-VIC000724` reported ₹13,720.67 (txn SIM-TXN000792, 2022-09-02 13:11:17.255066254)
- Path for SIM-REQ000018: ACC-0490 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T13:11:17.255066254 | SIM-VIC000724 | ACC-0490 | ₹13,720.67 | UPI | SIM-TXN000792 |

## Hold ledger
- SIM-REQ000018: ₹13,720.67, placed 2022-09-04T08:32:53.582847, active

## Deadlines
- notice: 2022-09-04T12:32:53.582847
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999
- decision: 2022-09-14T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-04T06:01:42.481082 system:ncrp: FLAGGED
- 2022-09-04T06:01:42.481082 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T08:32:53.582847 checker:officer-2: APPROVED
- 2022-09-04T08:32:53.582847 system: PROPOSED->HOLD_PLACED
- 2022-09-04T08:32:53.582847 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T08:32:53.582847 system:notices: CUSTOMER_NOTICE
- 2022-09-04T08:32:53.582847 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T15:59:53.529111 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-10T16:51:33.379990 customer: GRIEVANCE_RECEIVED
- 2022-09-10T16:51:33.379990 system: GRIEVANCE_ACKNOWLEDGED
- 2022-09-11T04:28:45.622597 system:notices: CUSTOMER_NOTICE
- 2022-09-11T04:28:45.622597 officer-2: UNDER_DECISION->REFERRED
