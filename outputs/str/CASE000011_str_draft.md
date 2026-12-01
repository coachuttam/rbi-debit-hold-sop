# STR narrative draft - CASE000011

> DRAFT - format to be aligned with FIU-IND requirements. Prepared from synthetic data for analyst review.

## Grounds of suspicion (written by LLM aml-student-typology2; check every sentence)

- Large payments from SIM-MULE000066 to SIM-BEN000023 occurred shortly after a UPI payment from SIM-VIC001061 to SIM-MULE000066 [F05, F06].
- A significant NEFT transfer also went from SIM-MULE000062 to SIM-BEN000023 [F07].
- The customer did not provide an explanation for these transactions by the deadline [F15].

## Facts (template, each sentence cites its fact)

- Account SIM-BEN000023 (savings, occupation homemaker, declared annual income ₹60,000.00) was opened on 2022-08-02. [F01]
- Police complaint SIM-REQ000024: victim account SIM-VIC001061 reported ₹5,623.14 paid to account SIM-MULE000066 on 2022-09-02 (transaction SIM-TXN001176). [F02]
- The bank's detection model scored the account 1.00 on 2022-09-11. [F03]
- Fund trace for SIM-REQ000024: SIM-MULE000066 -> SIM-BEN000023 (confidence 0.85). [F04]
- On 2022-09-02 account SIM-VIC001061 paid ₹5,623.14 to SIM-MULE000066 by UPI (transaction SIM-TXN001176). [F05]
- On 2022-09-03 account SIM-MULE000066 paid ₹197,798.12 to SIM-BEN000023 by UPI (transaction SIM-TXN001185). [F06]
- On 2022-09-10 account SIM-MULE000062 paid ₹441,100.25 to SIM-BEN000023 by NEFT (transaction SIM-TXN001108). [F07]
- A debit hold of ₹1,875.62 was placed on 2022-09-04 for SIM-REQ000024; its status is active. [F08]
- A debit hold of ₹144,857.34 was placed on 2022-09-11 for ALERT-SIM-BEN000023; its status is active. [F09]
- The notice deadline was 2022-09-04. [F10]
- The explanation deadline was 2022-09-11. [F11]
- The customer was notified and asked to explain on 2022-09-04. [F12]
- A reminder was sent to the customer on 2022-09-08. [F13]
- A reminder was sent to the customer on 2022-09-10. [F14]
- No explanation was received from the customer in time. [F15]
- Enhanced due diligence is not complete; the case status is REFERRED. [F16]
