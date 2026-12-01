# STR narrative draft - CASE000042

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- **[CHECK: amount 29834.99 not in cited facts; account SIM-VIC003930 not in cited facts]** The customer's account received a large payment of ₹168,690.56 from SIM-MULE000237 shortly after receiving ₹29,834.99 from SIM-VIC003930 [F05].
- The customer explained that friends had sent money which they asked to be passed on [F12].
- The transaction pattern shows funds moving from one mule account to the customer's account quickly [F02, F03, F05].
- The customer did not provide detailed information about the source or purpose of the funds [F12]. [F01, F05]

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000095 (savings, occupation student, declared annual income ₹30,000.00) was opened on 2022-08-22. [F01]
- Police complaint SIM-REQ000104: victim account SIM-VIC003930 reported ₹29,834.99 paid to account SIM-MULE000237 on 2022-09-03 (transaction SIM-TXN004489). [F02]
- Fund trace for SIM-REQ000104: SIM-MULE000237 -> SIM-BEN000095 (confidence 0.85). [F03]
- On 2022-09-03 account SIM-VIC003930 paid ₹29,834.99 to SIM-MULE000237 by NEFT (transaction SIM-TXN004489). [F04]
- On 2022-09-04 account SIM-MULE000237 paid ₹168,690.56 to SIM-BEN000095 by NEFT (transaction SIM-TXN004499). [F05]
- A debit hold of ₹14,032.65 was placed on 2022-09-05 for SIM-REQ000104; its status is active. [F06]
- The notice deadline was 2022-09-05. [F07]
- The explanation deadline was 2022-09-12. [F08]
- The decision deadline was 2022-09-17. [F09]
- The customer was notified and asked to explain on 2022-09-05. [F10]
- A reminder was sent to the customer on 2022-09-09. [F11]
- The customer gave an explanation on 2022-09-10. [F12]
- Enhanced due diligence is not complete; the case status is REFERRED. [F13]
