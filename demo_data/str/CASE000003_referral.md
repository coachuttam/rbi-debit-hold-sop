# Referral package CASE000003

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0350` (homemaker, opened 2022-08-19)
- Flow: police; state: REFERRED; generated 2022-09-11T11:01:58.637066
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹11,865 of the ₹2.4L balance traced from complaint SIM-REQ000015 via 1 hop; confidence 1.00.
- Path: ACC-0350.
- ₹756 of the ₹23,801 balance traced from complaint SIM-REQ000013 via 1 hop; confidence 1.00.

## Complaints, trace paths and alerts
- SIM-REQ000015: victim `SIM-VIC000631` reported ₹11,865.45 (txn SIM-TXN000690, 2022-09-02 12:29:50.847018353)
- SIM-REQ000013: victim `SIM-VIC000622` reported ₹13,016.04 (txn SIM-TXN000681, 2022-09-01 23:26:33.366629728)
- Path for SIM-REQ000015: ACC-0350 (confidence 1.00)
- Path for SIM-REQ000013: ACC-0350 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-01T23:26:33.366629728 | SIM-VIC000622 | ACC-0350 | ₹13,016.04 | IMPS | SIM-TXN000681 |
| 2022-09-02T12:29:50.847018353 | SIM-VIC000631 | ACC-0350 | ₹11,865.45 | IMPS | SIM-TXN000690 |

## Hold ledger
- SIM-REQ000015: ₹11,865.45, placed 2022-09-02T16:17:53.558823, active
- SIM-REQ000013: ₹756.10, placed 2022-09-04T23:16:43.979120, active

## Deadlines
- notice: 2022-09-02T20:17:53.558823
- explanation: 2022-09-09T23:59:59.999999
- no_response_referral: 2022-09-09T23:59:59.999999
- decision: 2022-09-15T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-02T14:39:27.513435 system:ncrp: FLAGGED
- 2022-09-02T14:39:27.513435 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T16:17:53.558823 checker:officer-2: APPROVED
- 2022-09-02T16:17:53.558823 system: PROPOSED->HOLD_PLACED
- 2022-09-02T16:17:53.558823 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T16:17:53.558823 system:notices: CUSTOMER_NOTICE
- 2022-09-02T16:17:53.558823 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-04T21:41:19.872882 system:ncrp: ANOTHER_SOURCE
- 2022-09-04T21:41:19.872882 maker:analyst-1: PROPOSED_LINE
- 2022-09-04T23:16:43.979120 checker:officer-2: APPROVED
- 2022-09-04T23:16:43.979120 system: HOLD_LINE_ADDED
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T00:00:00 system:notices: REMINDER_SENT
- 2022-09-08T05:39:35.602739 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-11T11:01:58.637066 system:notices: CUSTOMER_NOTICE
- 2022-09-11T11:01:58.637066 officer-2: UNDER_DECISION->REFERRED
