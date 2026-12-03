# KES-412 Import HSBC CSV statements (format 2026-07)

## Outcome
Kestrel imports HSBC business CSV statements in the July 2026 format and the matching engine sees the transactions.

## Signal
Fact: four customers emailed support about failed HSBC uploads since 22 July (support/inbox export 2026-08-04).
HSBC changed the export format, apparently in July.

## Scope in
- importers/hsbc.py
- importers/registry.py
- tests/importers/

## Scope out
- matching/

## Acceptance criteria
- The importer works correctly with the new format.
- Import is fast enough for large statements.
- All tests pass.

## Risk surface
Could affect other importers.

## Open questions
Should we keep supporting the old format?
