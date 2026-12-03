# STR narrative draft - CASE000035

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- **[CHECK: account SIM-BEN000085 not in cited facts]** Account SIM-BEN000085 received payments from SIM-MULE000221 and SIM-MULE000223, which were themselves recipients of payments from SIM-VIC003653 and SIM-VIC003697 [F02, F03, F06, F07].
- **[CHECK: account SIM-VIC003653 not in cited facts; account SIM-VIC003697 not in cited facts]** The amounts moved quickly from SIM-VIC003653 and SIM-VIC003697 to SIM-MULE000221 and SIM-MULE000223, then onward to SIM-BEN000085 [F08, F09, F10].
- The customer explained that friends sent money and they passed it along, but did not provide specific names or details [F18].
- The case is referred for further investigation due to the rapid movement of funds and lack of detailed explanation [F19].

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000085 (current, occupation salaried, declared annual income ₹300,000.00) was opened on 2022-08-10. [F01]
- Police complaint SIM-REQ000094: victim account SIM-VIC003653 reported ₹24,888.63 paid to account SIM-MULE000221 on 2022-09-02 (transaction SIM-TXN004163). [F02]
- Police complaint SIM-REQ000093: victim account SIM-VIC003697 reported ₹34,777.93 paid to account SIM-MULE000223 on 2022-09-04 (transaction SIM-TXN004222). [F03]
- Fund trace for SIM-REQ000094: SIM-MULE000221 -> SIM-BEN000085 (confidence 0.85). [F04]
- Fund trace for SIM-REQ000093: SIM-MULE000223 -> SIM-BEN000085 (confidence 0.85). [F05]
- On 2022-09-02 account SIM-VIC003653 paid ₹24,888.63 to SIM-MULE000221 by IMPS (transaction SIM-TXN004163). [F06]
- On 2022-09-04 account SIM-VIC003697 paid ₹34,777.93 to SIM-MULE000223 by IMPS (transaction SIM-TXN004222). [F07]
- On 2022-09-04 account SIM-MULE000221 paid ₹35,808.57 to SIM-BEN000085 by IMPS (transaction SIM-TXN004175). [F08]
- On 2022-09-06 account SIM-MULE000223 paid ₹16,755.58 to SIM-BEN000085 by IMPS (transaction SIM-TXN004224). [F09]
- On 2022-09-06 account SIM-MULE000223 paid ₹144,085.00 to SIM-BEN000085 by IMPS (transaction SIM-TXN004227). [F10]
- A debit hold of ₹2,339.36 was placed on 2022-09-05 for SIM-REQ000094; its status is active. [F11]
- A debit hold of ₹7,886.69 was placed on 2022-09-06 for SIM-REQ000093; its status is active. [F12]
- The notice deadline was 2022-09-05. [F13]
- The explanation deadline was 2022-09-12. [F14]
- The no response referral deadline was 2022-09-12. [F15]
- The decision deadline was 2022-09-14. [F16]
- The customer was notified and asked to explain on 2022-09-05. [F17]
- The customer gave an explanation on 2022-09-07. [F18]
- Enhanced due diligence is not complete; the case status is REFERRED. [F19]
