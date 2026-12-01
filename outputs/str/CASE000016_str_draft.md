# STR narrative draft - CASE000016

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- Account SIM-BEN000051 received a payment of ₹16,197.66 from SIM-MULE000136 shortly after SIM-VIC002230 paid ₹8,684.12 to SIM-MULE000136 [F05, F04].
- **[CHECK: amount 30000.0 not in cited facts]** The customer, a student with a declared annual income of ₹30,000.00, did not provide an explanation for the funds received [F09, F12].
- The transaction flow indicates a rapid movement of funds from one account to another, involving a mule account [F03]. [F05]

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000051 (savings, occupation student, declared annual income ₹30,000.00) was opened on 2022-08-10. [F01]
- Police complaint SIM-REQ000055: victim account SIM-VIC002230 reported ₹8,684.12 paid to account SIM-MULE000136 on 2022-09-03 (transaction SIM-TXN002515). [F02]
- Fund trace for SIM-REQ000055: SIM-MULE000136 -> SIM-BEN000051 (confidence 0.85). [F03]
- On 2022-09-03 account SIM-VIC002230 paid ₹8,684.12 to SIM-MULE000136 by IMPS (transaction SIM-TXN002515). [F04]
- On 2022-09-04 account SIM-MULE000136 paid ₹16,197.66 to SIM-BEN000051 by IMPS (transaction SIM-TXN002518). [F05]
- A debit hold of ₹485.82 was placed on 2022-09-04 for SIM-REQ000055; its status is active. [F06]
- The notice deadline was 2022-09-04. [F07]
- The explanation deadline was 2022-09-11. [F08]
- The customer was notified and asked to explain on 2022-09-04. [F09]
- A reminder was sent to the customer on 2022-09-08. [F10]
- A reminder was sent to the customer on 2022-09-10. [F11]
- No explanation was received from the customer in time. [F12]
- Enhanced due diligence is not complete; the case status is REFERRED. [F13]
