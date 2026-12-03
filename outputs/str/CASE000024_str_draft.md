# STR narrative draft - CASE000024

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- A large payment of ₹138,862.71 was made from SIM-MULE000182 to SIM-BEN000070 shortly after a smaller payment of ₹21,558.35 from SIM-VIC003037 to SIM-MULE000182 [F04, F05].
- **[CHECK: amount 60000.0 not in cited facts]** The customer SIM-BEN000070, a homemaker with a declared income of ₹60,000.00, received funds from SIM-MULE000182 [F03].
- The customer provided an explanation that friends had sent money which they asked her to pass on, but this explanation was unverified [F11, F12].
- The case is referred for further investigation due to the unusual fund flow and lack of complete due diligence [F13].

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000070 (savings, occupation homemaker, declared annual income ₹60,000.00) was opened on 2022-08-08. [F01]
- Police complaint SIM-REQ000080: victim account SIM-VIC003037 reported ₹21,558.35 paid to account SIM-MULE000182 on 2022-09-03 (transaction SIM-TXN003453). [F02]
- Fund trace for SIM-REQ000080: SIM-MULE000182 -> SIM-BEN000070 (confidence 0.85). [F03]
- On 2022-09-03 account SIM-VIC003037 paid ₹21,558.35 to SIM-MULE000182 by UPI (transaction SIM-TXN003453). [F04]
- On 2022-09-04 account SIM-MULE000182 paid ₹138,862.71 to SIM-BEN000070 by UPI (transaction SIM-TXN003455). [F05]
- A debit hold of ₹5,674.56 was placed on 2022-09-04 for SIM-REQ000080; its status is active. [F06]
- The notice deadline was 2022-09-05. [F07]
- The explanation deadline was 2022-09-11. [F08]
- The no response referral deadline was 2022-09-11. [F09]
- The decision deadline was 2022-09-14. [F10]
- The customer was notified and asked to explain on 2022-09-04. [F11]
- The customer gave an explanation on 2022-09-07. [F12]
- Enhanced due diligence is not complete; the case status is REFERRED. [F13]
