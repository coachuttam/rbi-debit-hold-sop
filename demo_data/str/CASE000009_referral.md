# Referral package CASE000009

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0042` (salaried, opened 2022-08-08)
- Flow: police; state: REFERRED; generated 2022-09-11T11:31:26.223018
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹1,413 of the ₹8,926 balance traced from complaint SIM-REQ000040 via 1 hop; confidence 1.00.
- Path: ACC-0042.

## Complaints, trace paths and alerts
- SIM-REQ000040: victim `SIM-VIC001555` reported ₹47,427.79 (txn SIM-TXN001738, 2022-09-03 05:59:01.143343346)
- Path for SIM-REQ000040: ACC-0042 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-03T05:59:01.143343346 | SIM-VIC001555 | ACC-0042 | ₹47,427.79 | UPI | SIM-TXN001738 |

## Hold ledger
- SIM-REQ000040: ₹1,412.91, placed 2022-09-04T03:23:17.111694, active

## Deadlines
- notice: 2022-09-04T07:23:17.111694
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999
- decision: 2022-09-14T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-03T21:33:01.936510 system:ncrp: FLAGGED
- 2022-09-03T21:33:01.936510 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T03:23:17.111694 checker:officer-2: APPROVED
- 2022-09-04T03:23:17.111694 system: PROPOSED->HOLD_PLACED
- 2022-09-04T03:23:17.111694 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T03:23:17.111694 system:notices: CUSTOMER_NOTICE
- 2022-09-04T03:23:17.111694 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-07T21:19:15.227569 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T11:31:26.223018 system:notices: CUSTOMER_NOTICE
- 2022-09-11T11:31:26.223018 officer-2: UNDER_DECISION->REFERRED
