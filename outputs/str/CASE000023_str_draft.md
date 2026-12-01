# STR narrative draft - CASE000023

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- A large UPI payment of ₹356,970.56 was made from SIM-MULE000182 to SIM-BEN000071 shortly after a smaller payment of ₹21,558.35 from SIM-VIC003037 to SIM-MULE000182 [F04, F05].
- The customer's account SIM-BEN000071 received funds from a mule account linked to a victim account, indicating possible layering [F03].
- The customer was notified and given time to explain the transactions but did not provide any justification [F09, F12].

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000071 (savings, occupation student, declared annual income ₹30,000.00) was opened on 2022-08-19. [F01]
- Police complaint SIM-REQ000080: victim account SIM-VIC003037 reported ₹21,558.35 paid to account SIM-MULE000182 on 2022-09-03 (transaction SIM-TXN003453). [F02]
- Fund trace for SIM-REQ000080: SIM-MULE000182 -> SIM-BEN000071 (confidence 0.85). [F03]
- On 2022-09-03 account SIM-VIC003037 paid ₹21,558.35 to SIM-MULE000182 by UPI (transaction SIM-TXN003453). [F04]
- On 2022-09-04 account SIM-MULE000182 paid ₹356,970.56 to SIM-BEN000071 by UPI (transaction SIM-TXN003456). [F05]
- A debit hold of ₹14,587.43 was placed on 2022-09-04 for SIM-REQ000080; its status is active. [F06]
- The notice deadline was 2022-09-05. [F07]
- The explanation deadline was 2022-09-11. [F08]
- The customer was notified and asked to explain on 2022-09-04. [F09]
- A reminder was sent to the customer on 2022-09-08. [F10]
- A reminder was sent to the customer on 2022-09-10. [F11]
- No explanation was received from the customer in time. [F12]
- Enhanced due diligence is not complete; the case status is REFERRED. [F13]
