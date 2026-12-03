## What this does
Consolidates three duplicate outstanding-balance helpers into one canonical helper, `outstanding_amount` (payables/balances.py:4). The proposal and the ageing report now call it.

## Acceptance criteria
- No behaviour change: the three helpers computed the same thing.
- The proposal still skips unapproved invoices and held suppliers (payables/proposal.py:9).
- The ageing report still shows payments with the bank in their own column.

## Tests
- 9 tests pass (python3 -m unittest).

## Outside expected scope
None.

## Least sure about
Whether the ageing report rounds differently.
