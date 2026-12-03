# Referral package CASE000035

> mule-sop-referral/0.1: Internal schema of the Mule SOP Module prototype; not an official NCRP-CFCFRMS or FIU-IND format. Synthetic data only.

- Account: `ACC-0295` (salaried, opened 2022-08-10)
- Flow: police; state: REFERRED; generated 2022-09-08T14:05:22.251456
- Referred to: Jurisdictional Police Authority: the police station the complaint was routed to via NCRP-CFCFRMS (where it came that way), else the police station with jurisdiction over the servicing branch

## Reasons
- ₹2,339 of the ₹37,257 balance traced from complaint SIM-REQ000094 via 2 hops; confidence 0.85.
- Path: ACC-0169 -> ACC-0295.
- ₹7,887 of the ₹2.6L balance traced from complaint SIM-REQ000093 via 2 hops; confidence 0.85.
- Path: ACC-0563 -> ACC-0295.

## Complaints, trace paths and alerts
- SIM-REQ000094: victim `SIM-VIC003653` reported ₹24,888.63 (txn SIM-TXN004163, 2022-09-02 09:18:37.437576437)
- SIM-REQ000093: victim `SIM-VIC003697` reported ₹34,777.93 (txn SIM-TXN004222, 2022-09-04 16:59:16.690938860)
- Path for SIM-REQ000094: ACC-0169 -> ACC-0295 (confidence 0.85)
- Path for SIM-REQ000093: ACC-0563 -> ACC-0295 (confidence 0.85)

## Transactions
| time | from | to | amount | channel | id |
|---|---|---|---|---|---|
| 2022-09-02T09:18:37.437576437 | SIM-VIC003653 | ACC-0169 | ₹24,888.63 | IMPS | SIM-TXN004163 |
| 2022-09-04T16:59:16.690938860 | SIM-VIC003697 | ACC-0563 | ₹34,777.93 | IMPS | SIM-TXN004222 |
| 2022-09-04T21:42:19.525065582 | ACC-0169 | ACC-0295 | ₹35,808.57 | IMPS | SIM-TXN004175 |
| 2022-09-06T00:42:18.263198806 | ACC-0563 | ACC-0295 | ₹16,755.58 | IMPS | SIM-TXN004224 |
| 2022-09-06T10:04:33.409988857 | ACC-0563 | ACC-0295 | ₹144,085.00 | IMPS | SIM-TXN004227 |

## Hold ledger
- SIM-REQ000094: ₹2,339.36, placed 2022-09-05T08:49:06.754817, active
- SIM-REQ000093: ₹7,886.69, placed 2022-09-06T16:26:23.286593, active

## Deadlines
- notice: 2022-09-05T12:49:06.754817
- explanation: 2022-09-12T23:59:59.999999
- no_response_referral: 2022-09-12T23:59:59.999999
- decision: 2022-09-14T23:59:59.999999

## Customer explanation (customer's own words, unverified)
> Some friends sent me money and I passed it on as they asked\. I do not remember who they were\.

## Timeline (audit log)
- 2022-09-05T07:24:17.614818 system:ncrp: FLAGGED
- 2022-09-05T07:24:17.614818 maker:analyst-1: FLAGGED->PROPOSED
- 2022-09-05T08:49:06.754817 checker:officer-2: APPROVED
- 2022-09-05T08:49:06.754817 system: PROPOSED->HOLD_PLACED
- 2022-09-05T08:49:06.754817 system:notices: HOLD_PLACED->NOTIFIED
- 2022-09-05T08:49:06.754817 system:notices: CUSTOMER_NOTICE
- 2022-09-05T08:49:06.754817 system: NOTIFIED->AWAITING_EXPLANATION
- 2022-09-06T13:28:17.938370 system:ncrp: ANOTHER_SOURCE
- 2022-09-06T13:28:17.938370 maker:analyst-1: PROPOSED_LINE
- 2022-09-06T16:26:23.286593 checker:officer-2: APPROVED
- 2022-09-06T16:26:23.286593 system: HOLD_LINE_ADDED
- 2022-09-07T01:24:27.510885 customer: AWAITING_EXPLANATION->UNDER_DECISION
- 2022-09-08T14:05:22.251456 system:notices: CUSTOMER_NOTICE
- 2022-09-08T14:05:22.251456 officer-2: UNDER_DECISION->REFERRED
