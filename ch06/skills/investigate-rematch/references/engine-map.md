# Matching engine rule order

## 1. exact reference
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 2. reference prefix
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 3. amount and date window
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 4. amount within tolerance
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 5. split payment
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 6. partial payment
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 7. overpayment credit
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 8. fee deduction
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 9. FX difference
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 10. duplicate guard
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.

## 11. manual override
Fires when the earlier rules have not matched. Inputs: amount, value date, reference, counterparty.
Defined in `ledgerd/matching/engine.py`; thresholds in `ledgerd/matching/tolerances.py`.
Known traps: statement lines with a corrected amount re-enter at this rule, not at rule 1.
