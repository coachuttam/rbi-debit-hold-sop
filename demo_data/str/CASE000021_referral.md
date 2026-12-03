# Referral package CASE000021

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0632` (homemaker, opened 2020-07-03)
- Flow: police; state: REFERRED; generated 2022-09-11T22:53:50.904463
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹40,239 of the ₹5.1L balance traced from complaint SIM-REQ000115 via 1 hop; confidence 1.00.
- Path: ACC-0632.

## Complaints, trace paths and alerts
- SIM-REQ000115: victim `SIM-VIC004424` reported ₹40,239.43 (txn SIM-TXN005077, 2022-09-04 00:59:37.688078866)
- Path for SIM-REQ000115: ACC-0632 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-04T00:59:37.688078866 | SIM-VIC004424 | ACC-0632 | ₹40,239.43 | IMPS | SIM-TXN005077 |

## Hold ledger
- SIM-REQ000115: ₹40,239.43, placed 2022-09-04T14:33:09.874045, active

## Deadlines
- notice: 2022-09-04T18:33:09.874045
- explanation: 2022-09-11T23:59:59.999999
- no_response_referral: 2022-09-11T23:59:59.999999
- decision: 2022-09-17T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-04T10:13:52.230319 system:ncrp: FLAGGED
- 2022-09-04T10:13:52.230319 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-04T14:33:09.874045 checker:officer-2: APPROVED
- 2022-09-04T14:33:09.874045 system: PROPOSED->HOLD_PLACED
- 2022-09-04T14:33:09.874045 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-04T14:33:09.874045 system:notices: CUSTOMER_NOTICE
- 2022-09-04T14:33:09.874045 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T00:00:00 system:notices: REMINDER_SENT
- 2022-09-10T10:30:38.116701 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T22:53:50.904463 system:notices: CUSTOMER_NOTICE
- 2022-09-11T22:53:50.904463 officer-2: UNDER_DECISION->REFERRED
