# STR narrative draft - CASE000008

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- Account SIM-BEN000033 received multiple payments from accounts SIM-MULE000097, SIM-MULE000099, and SIM-MULE000102, which were themselves recipients of payments from victim accounts [F05, F07, F12, F13].
- **[CHECK: account SIM-BEN000033 not in cited facts]** The amounts paid from victim accounts to mule accounts were large and then transferred to SIM-BEN000033 shortly after [F02, F03, F04].
- The timing and flow of funds suggest layering and potential structuring [F08, F09, F10, F11, F12, F13].
- The customer provided an explanation but did not clarify the source or purpose of the funds [F24].
- The case is referred for further investigation due to incomplete due diligence [F25].

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000033 (savings, occupation student, declared annual income ₹30,000.00) was opened on 2022-08-09. [F01]
- Police complaint SIM-REQ000040: victim account SIM-VIC001555 reported ₹47,427.79 paid to account SIM-MULE000097 on 2022-09-03 (transaction SIM-TXN001738). [F02]
- Police complaint SIM-REQ000039: victim account SIM-VIC001603 reported ₹34,669.43 paid to account SIM-MULE000099 on 2022-09-07 (transaction SIM-TXN001788). [F03]
- Police complaint SIM-REQ000041: victim account SIM-VIC001623 reported ₹31,265.67 paid to account SIM-MULE000102 on 2022-09-05 (transaction SIM-TXN001811). [F04]
- Fund trace for SIM-REQ000040: SIM-MULE000097 -> SIM-BEN000033 (confidence 0.85). [F05]
- Fund trace for SIM-REQ000039: SIM-MULE000099 -> SIM-BEN000033 (confidence 0.85). [F06]
- Fund trace for SIM-REQ000041: SIM-MULE000102 -> SIM-BEN000033 (confidence 0.85). [F07]
- On 2022-09-03 account SIM-VIC001555 paid ₹47,427.79 to SIM-MULE000097 by UPI (transaction SIM-TXN001738). [F08]
- On 2022-09-03 account SIM-MULE000097 paid ₹290,710.58 to SIM-BEN000033 by UPI (transaction SIM-TXN001749). [F09]
- On 2022-09-05 account SIM-VIC001623 paid ₹31,265.67 to SIM-MULE000102 by NEFT (transaction SIM-TXN001811). [F10]
- On 2022-09-07 account SIM-VIC001603 paid ₹34,669.43 to SIM-MULE000099 by UPI (transaction SIM-TXN001788). [F11]
- On 2022-09-07 account SIM-MULE000102 paid ₹1,153,980.72 to SIM-BEN000033 by NEFT (transaction SIM-TXN001834). [F12]
- On 2022-09-07 account SIM-MULE000099 paid ₹533,559.41 to SIM-BEN000033 by UPI (transaction SIM-TXN001790). [F13]
- A debit hold of ₹46,014.88 was placed on 2022-09-03 for SIM-REQ000040; its status is active. [F14]
- A debit hold of ₹31,379.72 was placed on 2022-09-08 for SIM-REQ000039; its status is active. [F15]
- A debit hold of ₹4,240.66 was placed on 2022-09-08 for SIM-REQ000041; its status is active. [F16]
- The notice deadline was 2022-09-04. [F17]
- The explanation deadline was 2022-09-10. [F18]
- The no response referral deadline was 2022-09-10. [F19]
- The decision deadline was 2022-09-16. [F20]
- The customer was notified and asked to explain on 2022-09-03. [F21]
- A reminder was sent to the customer on 2022-09-07. [F22]
- A reminder was sent to the customer on 2022-09-09. [F23]
- The customer gave an explanation on 2022-09-09. [F24]
- Enhanced due diligence is not complete; the case status is REFERRED. [F25]
