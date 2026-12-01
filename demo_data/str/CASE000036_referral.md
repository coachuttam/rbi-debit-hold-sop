# Referral package CASE000036

> mule-sop-referral/0.1: Internal schema of the AMLOCK mule SOP prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0596` (student, opened 2022-08-02)
- Flow: police; state: REFERRED; generated 2022-09-09T06:18:41.812688

## Reasons
- ₹809 of the ₹14,100 balance traced from complaint SIM-REQ000094 via 2 hops; confidence 0.85.
- Path: ACC-0110 -> ACC-0596.
- ₹6,128 of the ₹2.5L balance traced from complaint SIM-REQ000093 via 2 hops; confidence 0.85.
- Path: ACC-0564 -> ACC-0596.

## Complaints, trace paths and alerts
- SIM-REQ000094: victim `SIM-VIC003653` reported ₹24,888.63 (txn SIM-TXN004163, 2022-09-02 09:18:37.437576437)
- SIM-REQ000093: victim `SIM-VIC003697` reported ₹34,777.93 (txn SIM-TXN004222, 2022-09-04 16:59:16.690938860)
- Path for SIM-REQ000094: ACC-0110 -> ACC-0596 (confidence 0.85)
- Path for SIM-REQ000093: ACC-0564 -> ACC-0596 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T09:18:37.437576437 | SIM-VIC003653 | ACC-0110 | ₹24,888.63 | IMPS | SIM-TXN004163 |
| 2022-09-03T12:48:51.309813257 | ACC-0110 | ACC-0596 | ₹3,862.17 | IMPS | SIM-TXN004173 |
| 2022-09-04T01:47:17.879232280 | ACC-0110 | ACC-0596 | ₹8,524.19 | IMPS | SIM-TXN004174 |
| 2022-09-04T16:59:16.690938860 | SIM-VIC003697 | ACC-0564 | ₹34,777.93 | IMPS | SIM-TXN004222 |
| 2022-09-06T01:23:39.065711361 | ACC-0564 | ACC-0596 | ₹10,052.24 | IMPS | SIM-TXN004225 |
| 2022-09-06T08:38:20.676042145 | ACC-0564 | ACC-0596 | ₹114,927.57 | IMPS | SIM-TXN004226 |

## Hold ledger
- SIM-REQ000094: ₹809.20, placed 2022-09-05T10:30:01.672566, active
- SIM-REQ000093: ₹6,128.28, placed 2022-09-06T15:59:42.621238, active

## Deadlines
- notice: 2022-09-05T14:30:01.672566
- explanation: 2022-09-12T23:59:59.999999
- decision: 2022-09-13T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked. I do not remember who they were.

## Timeline (audit log)
- 2022-09-05T07:24:17.614818 system:ncrp: FLAGGED
- 2022-09-05T07:24:17.614818 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T10:30:01.672566 checker:officer-2: APPROVED
- 2022-09-05T10:30:01.672566 system: PROPOSED->HOLD_PLACED
- 2022-09-05T10:30:01.672566 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T10:30:01.672566 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T13:28:17.938370 system:ncrp: ANOTHER_SOURCE
- 2022-09-06T13:28:17.938370 maker:analyst-1: PROPOSED_LINE
- 2022-09-06T15:04:06.370069 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-06T15:59:42.621238 checker:officer-2: APPROVED
- 2022-09-06T15:59:42.621238 system: HOLD_LINE_ADDED
- 2022-09-09T06:18:41.812688 officer-2: UNDER_DECISION->REFERRED
