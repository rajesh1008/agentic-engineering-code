---
always: true
---
# AGENTS.md for ledgerd (Kestrel Ledger)

## About this repository
ledgerd is Kestrel's main application. It is a Django 3.2 project on Python 3.9 with Postgres 13, Celery workers
and a React front end in a separate repository (ledger-web). It reconciles bank statements against invoices and
payments for about 420 customers. The code is organised as follows:

- `ledgerd/accounts/` customer accounts, users, permissions
- `ledgerd/importers/` statement importers, one module per bank format, registered in `importers/registry.py`
- `ledgerd/matching/` the matching engine (rules, tolerances, scoring, the rematch job)
- `ledgerd/posting/` journal postings, VAT, rounding, adjustments
- `ledgerd/reports/` customer reports and exports
- `ledgerd/api/` the REST API used by ledger-web
- `ledgerd/tasks/` Celery task definitions
- `ledgerd/settings/` settings modules per environment
- `tests/` the test suite, mirroring the package layout
- `scripts/` one-off scripts, some of them still used by support

## Commands
- Run the fast tests with `make test-fast` (about 4 minutes). Run `make test` before pushing (about 38 minutes in CI).
- Lint with `make lint` (ruff and the import-boundary checker).
- Create migrations with `python manage.py makemigrations <app>`; never hand-write the numbering.
- Start the local stack with `make up`; it needs Docker and about 6 GB of memory.

## Money
- Amounts are `Decimal`, never `float`. Quantize with `money.quantize()`, which uses ROUND_HALF_EVEN.
- Never compare amounts with `==` after arithmetic; use `money.equal()`.
- Currency codes are ISO 4217 strings. Never infer currency from the customer's country.
- VAT is computed per line, then summed. Do not compute VAT on the invoice total.
- Adjustments are posted as new journal lines. Never update or delete a posted line.

## Migrations
- Never edit a migration that has been applied. Applied migrations are listed in `MIGRATIONS_APPLIED.txt`.
- Data migrations must be reversible or carry a comment explaining why they are not.
- Large tables (postings, statement_lines) need `atomic = False` and batched updates.

## Importers
- Each importer has a fixture file per known format version under `tests/fixtures/statements/<bank>/`.
- Do not remove support for an old format when adding a new one. Customers upload old statements for months.
- The registry key is the bank slug plus the format version, for example `hsbc_2026_07`.
- Large statements (over 20,000 rows) must stream; do not load the whole file into memory.

## Matching
- The matching engine is old and fragile. Be careful with it.
- Tolerances live in `matching/tolerances.py`. Do not change a tolerance without a ticket that says so.
- The rematch job must be idempotent. It was not, once, and that cost a weekend.

## Front end
- ledger-web uses React 18 with TypeScript. Prefer function components and hooks.
- Use the design-system components from `@kestrel/ui`; do not add new CSS files.
- Dates are shown in the customer's locale; amounts always with the currency code.

## Celery
- Tasks must be idempotent and safe to retry. Use `acks_late=True` for posting tasks.
- Do not call `.get()` on a result inside another task.
- Long tasks report progress through `tasks.progress.update()`.

## Testing
- Use factories from `tests/factories.py`, not fixtures, for new tests.
- Never comment out a failing test. Fix it or delete it with a reason in the commit message.
- Known flaky tests: `test_rematch_tolerance`, `test_statement_upload_large`, `test_celery_retry_posting`.
  If one fails, re-run once before investigating.

## Style
- Follow PEP 8 and the ruff configuration. Type hints on new functions.
- Prefer small functions. Avoid clever comprehensions in posting code.
- Use British English in user-facing strings (colour, organisation).

## Security
- Be careful with customer data.
- Never log full bank account numbers; use `mask_account()`.
- Never commit secrets. Settings read secrets from the environment.

## Pull requests
- Fill in the PR template, including the Contract field and "least sure about".
- Keep PRs under 400 changed lines where possible.
- Agent PRs on `matching/` and `posting/` need two approvals.
