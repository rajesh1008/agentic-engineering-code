# KES-418 Duplicate upload warning (rewritten in EARS, 2 September 2026)

## Outcome
A finance user who uploads the same statement file twice in one day is warned before any transaction is imported a second time.

## Acceptance criteria
- When a file whose SHA-256 matches an upload from the same customer in the last 24 hours is uploaded, the importer shall return status "duplicate" and import 0 transactions (test_duplicate_same_day).
- If the duplicate check cannot read the upload log, then the importer shall reject the upload with status "retry" (test_duplicate_log_unavailable).
- Importing tests/fixtures/hsbc_2026_07.csv twice on different days still yields 212 transactions each time (test_duplicate_next_day).
- The duplicate check adds less than 50 ms to an upload.
- The warning is clear to the user.
