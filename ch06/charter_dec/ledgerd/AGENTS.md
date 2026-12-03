# ledgerd: agent instructions
Owner: Anjali Rao. Re-read aloud on the first Monday of each month. Every line traces to something that went wrong;
when the cause is fixed for good, delete the line.

## What this is
ledgerd is Kestrel Ledger's reconciliation service: it imports bank statements, matches statement lines to invoices,
and posts adjustments to customers' ledgers. Python 3.9, Django 3.2 (4.2 upgrade under way), Postgres 13, Celery.
Customers reconcile against their bank to the penny, so a 1p error is a defect, not a rounding difference.

## What this is not
- Not the front end. ledger-web has its own AGENTS.md.
- Not a payments system: ledgerd never moves money, it records what the bank says moved.
- Not the place for eligibility or pricing logic; those live in billing, which ledgerd calls over HTTP.

## Words that mean one thing here
See glossary.md for the full list. The four that cause most mistakes:
- match: the engine's pairing of one statement line to one invoice. matched: the status a customer sees.
- adjustment: a new journal line that corrects an earlier one. Never an edit to a posted line.
- statement line: one row of a bank statement after import. Not a "transaction".
- posting: writing journal lines. Postings are idempotent on the business key.

## How to work
- Run `make test-fast` before every commit; `make test` runs in CI (38 minutes). `make lint` and `make typecheck` too.
- Never comment out a test. Delete it or fix it, and say which in the PR.
- Known flaky: `test_rematch_tolerance`. Re-run once before investigating.
- New dependencies need a ticket that names them. Money has one library: `ledgerd/money.py` (ADR-0004).
- Prefer the shape of the code around you; when this file and the code disagree, say so in the PR and follow the code.

## Iron laws (the pre-commit gate also enforces these)
- **IRON.** Never edit a file listed in `MIGRATIONS_APPLIED.txt`; write a new migration.
- **IRON.** Posted journal lines are immutable. Corrections are new adjustment lines.
- **IRON.** Never commit secrets or customer statement files; fixtures are anonymised.

## Where deeper material lives (loads when you touch the path; you do not need to read it first)
- `rules/money.md`: posting/, money.py. `rules/matching.md`: matching/. `rules/importers.md`: importers/.
- `rules/migrations.md`: any migrations/ folder. `rules/celery.md`: tasks/.
- Skills (load by name when the task fits): add-statement-importer, write-migration, investigate-rematch,
  change-money-path, django-upgrade-step, session-handoff, reproduce-disputed-balance.
- Decisions: `docs/adr/`. Runbooks: `docs/runbooks/`.

## Reviews
- Agent PRs on `ledgerd/matching/` and `ledgerd/posting/` need two approvals.
- Fill in the PR template's Contract field and "least sure about".

## When stuck
- If the task is ambiguous, stop and comment on the ticket with the question and two candidate answers.
- If a session repeats itself or passes 60% of the window, run the session-handoff skill and stop.
- If a test fails for a reason unrelated to your change, stop and ask before touching it.
