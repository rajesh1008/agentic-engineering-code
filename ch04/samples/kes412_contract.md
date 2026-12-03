# KES-412 Import HSBC CSV statements (format 2026-07)

## Outcome
An HSBC business CSV statement in the July 2026 format imports into ledger with one transaction per data row, and the existing HSBC format still imports unchanged.

## Signal
Fact: four customers reported failed HSBC uploads since 22 July (support export, tickets SUP-2291, SUP-2296, SUP-2301, SUP-2310).
Fact: the new export adds a "Transaction Ref" column and uses DD/MM/YYYY dates (samples/hsbc_2026_07.csv:1-3).
Assumption: no other bank in the registry shares the HSBC header signature.

## Scope in
- importers/hsbc.py
- importers/registry.py (header detection only)
- tests/importers/test_hsbc.py
- tests/fixtures/hsbc_2026_07.csv

## Scope out
- matching/ (no changes to the matching engine)
- importers/ other than hsbc.py
- posting/ and any database migration

## Acceptance criteria
- Importing tests/fixtures/hsbc_2026_07.csv yields exactly 212 transactions whose amounts sum to 50,488.23 GBP.
- Importing tests/fixtures/hsbc_2025.csv still yields 180 transactions (test_hsbc_legacy passes unchanged).
- A 50,000-row synthetic statement imports in under 4 seconds on the CI runner (test_hsbc_large).
- No test under tests/importers/ is skipped or deleted on this branch.

## Risk surface
Header detection in importers/registry.py runs for every upload; check that the Barclays and Lloyds fixtures still route to their own importers (tests/importers/test_registry.py).

## Open questions
- Should rows with an empty "Transaction Ref" be rejected? Default: accept and log a warning; cost of guessing wrong is low (warning only).

## Context budget
- Must load: this contract, importers/hsbc.py, tests/importers/test_hsbc.py
- Can defer: docs/importers.md
- Do not load: matching/, posting/
