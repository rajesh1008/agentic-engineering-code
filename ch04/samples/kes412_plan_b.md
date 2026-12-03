# Plan for KES-412
Acceptance criteria (restated): 212 rows summing to 50,488.23; legacy file still 180 rows; 50k rows under 4 s; no skipped tests.
1. Add tests/fixtures/hsbc_2026_07.csv and failing tests in tests/importers/test_hsbc.py.
2. Detect the 2026-07 header in importers/registry.py (header detection only).
3. Parse DD/MM/YYYY and the Transaction Ref column in importers/hsbc.py; keep the legacy path.
4. Run tests/importers/ and the registry tests.
Assumptions: the Barclays and Lloyds headers never contain "Transaction Ref" (will check tests/importers/test_registry.py first).
Open question: empty Transaction Ref -> following the contract default (accept, log a warning).
