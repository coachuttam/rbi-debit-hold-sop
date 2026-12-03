# Referral package CASE000071

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0144` (student, opened 2020-08-25)
- Flow: police; state: REFERRED; generated 2022-09-10T06:43:01.812849
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹18,168 of the ₹7.2L balance traced from complaint SIM-REQ000112 via 1 hop; confidence 1.00.
- Path: ACC-0144.

## Complaints, trace paths and alerts
- SIM-REQ000112: victim `SIM-VIC004255` reported ₹18,167.50 (txn SIM-TXN004872, 2022-09-04 11:50:27.791484665)
- Path for SIM-REQ000112: ACC-0144 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T11:50:27.791484665 | SIM-VIC004255 | ACC-0144 | ₹18,167.50 | NEFT | SIM-TXN004872 |

## Hold ledger
- SIM-REQ000112: ₹18,167.50, placed 2022-09-06T17:53:06.204303, active

## Deadlines
- notice: 2022-09-06T21:53:06.204303
- explanation: 2022-09-13T23:59:59.999999
- no_response_referral: 2022-09-13T23:59:59.999999
- decision: 2022-09-15T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-06T14:48:13.480640 system:ncrp: FLAGGED
- 2022-09-06T14:48:13.480640 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-06T17:53:06.204303 checker:officer-2: APPROVED
- 2022-09-06T17:53:06.204303 system: PROPOSED->HOLD_PLACED
- 2022-09-06T17:53:06.204303 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-06T17:53:06.204303 system:notices: CUSTOMER_NOTICE
- 2022-09-06T17:53:06.204303 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:31:47.653782 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-10T06:43:01.812849 system:notices: CUSTOMER_NOTICE
- 2022-09-10T06:43:01.812849 officer-2: UNDER_DECISION->REFERRED
