# Referral package CASE000003

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0168` (homemaker, opened 2022-08-19)
- Flow: police; state: REFERRED; generated 2022-09-08T02:28:17.282888

## Reasons
- ₹11,865 of the ₹2.4L balance traced from complaint SIM-REQ000015 via 1 hop; confidence 1.00.
- Path: ACC-0168.
- ₹756 of the ₹23,801 balance traced from complaint SIM-REQ000013 via 1 hop; confidence 1.00.

## Complaints, trace paths and alerts
- SIM-REQ000015: victim `SIM-VIC000631` reported ₹11,865.45 (txn SIM-TXN000690, 2022-09-02 12:29:50.847018353)
- SIM-REQ000013: victim `SIM-VIC000622` reported ₹13,016.04 (txn SIM-TXN000681, 2022-09-01 23:26:33.366629728)
- Path for SIM-REQ000015: ACC-0168 (confidence 1.00)
- Path for SIM-REQ000013: ACC-0168 (confidence 1.00)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-01T23:26:33.366629728 | SIM-VIC000622 | ACC-0168 | ₹13,016.04 | IMPS | SIM-TXN000681 |
| 2022-09-02T12:29:50.847018353 | SIM-VIC000631 | ACC-0168 | ₹11,865.45 | IMPS | SIM-TXN000690 |

## Hold ledger
- SIM-REQ000015: ₹11,865.45, placed 2022-09-02T16:17:53.558823, active
- SIM-REQ000013: ₹756.10, placed 2022-09-05T03:27:12.061993, active

## Deadlines
- notice: 2022-09-02T20:17:53.558823
- explanation: 2022-09-09T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-02T14:39:27.513435 system:ncrp: FLAGGED
- 2022-09-02T14:39:27.513435 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-02T16:17:53.558823 checker:officer-2: APPROVED
- 2022-09-02T16:17:53.558823 system: PROPOSED->HOLD_PLACED
- 2022-09-02T16:17:53.558823 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-02T16:17:53.558823 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-04T21:41:19.872882 system:ncrp: ANOTHER_SOURCE
- 2022-09-04T21:41:19.872882 maker:analyst-1: PROPOSED_LINE
- 2022-09-05T03:27:12.061993 checker:officer-2: APPROVED
- 2022-09-05T03:27:12.061993 system: HOLD_LINE_ADDED
- 2022-09-06T00:00:00 system:notices: REMINDER_SENT
- 2022-09-06T20:53:34.991605 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-08T02:28:17.282888 officer-2: UNDER_DECISION->REFERRED
