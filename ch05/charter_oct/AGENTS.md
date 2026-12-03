---
always: true
---
# AGENTS.md for ledgerd
Every line here traces to something that went wrong. If you fix the cause, delete the line.

- Tests: `make test-fast` before every commit; `make test` runs in CI. Never comment out a test.
- Migrations: create with `python manage.py makemigrations <app>`. Never edit a file listed in MIGRATIONS_APPLIED.txt.
- Money: amounts are Decimal; round once per line with money.quantize(). Posted journal lines are immutable.
- matching/tolerances.py changes only with a ticket that names the tolerance and the new value.
- Importers: add a module per format version; never rename a registry key; keep the old format's test.
- Known flaky: test_rematch_tolerance. Re-run once before investigating.
- Agent PRs on matching/ and posting/ need two approvals; fill in Contract and "least sure about".
- Path-scoped rules live in rules/. They load when you touch matching paths; you do not need to read them first.
