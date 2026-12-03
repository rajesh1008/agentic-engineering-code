# Recon report: matching core (Tom Whitlock and Divya Menon with the recon skill, 4-8 March 2030)

## Claims
- Lines are not independent: before matching, every identified line is filed under (customer, value date) in module state [legacy/matching_engine_2016.py:87 "_PAYER_DAY"].
- The module state is a global rebuilt on every call, so two concurrent calls in one process corrupt each other [legacy/matching_engine_2016.py:20 "_PAYER_DAY = {}"].
- Two or more unmatched lines from one payer on one value date are matched as a group against that payer's oldest open invoices [legacy/matching_engine_2016.py:110 "len(group) > 1"].
- The group tolerance is one penny per line in the group [legacy/matching_engine_2016.py:116 "TOLERANCE_PENCE * len(group)"].
- A payer whose name is unknown is identified through a habits table keyed on payer account [legacy/matching_engine_2016.py:55 "HABITS"].
- The habits table is filled by learn_habit, which has no caller in the module [legacy/matching_engine_2016.py:46 "def learn_habit"].
- Only the first 18 characters of the normalised reference are searched [legacy/matching_engine_2016.py:31 "REF_FIELD_LIMIT"].
- The date window is seven business days either side of the due date [legacy/matching_engine_2016.py:134 "DATE_WINDOW"].
- The holiday list stops at 26 December 2019, so later bank holidays count as business days [legacy/matching_engine_2016.py:16 "2019-12-26"].
- In the last three calendar days of the customer's financial year, amount-only matches are held for review [legacy/matching_engine_2016.py:131 "year-end review"].
- More than one candidate on amount and date means hold as ambiguous [legacy/matching_engine_2016.py:139 "ambiguous"].
- Candidates are ordered by due date, then invoice number [legacy/matching_engine_2016.py:96 "i[\"due\"], i[\"number\"]"].
- The fuzzy matcher is behind a flag that has been off since March 2018 [legacy/matching_engine_2016.py:9 "ENABLE_FUZZY_V2 = False"].
- match_by_cheque_number has no callers and cheques stopped in 2017 [legacy/matching_engine_2016.py:61 "cheques stopped"].
- A reference hit with the wrong amount is posted as a part payment, not held [legacy/matching_engine_2016.py:107 "part"].
- The engine does not post anything; it returns decisions [legacy/matching_engine_2016.py:76 "Returns a list of decisions"].

## Hypotheses (no citation yet)
- (hypothesis) The 18-character limit copied a 2016 bank's reference field and is no longer needed.
- (hypothesis) The year-end hold was added for one customer's auditors.
- (hypothesis) The group pass exists because some payers split one remittance into several transfers.
- (hypothesis) Nobody has edited the habits table by hand since 2022.
