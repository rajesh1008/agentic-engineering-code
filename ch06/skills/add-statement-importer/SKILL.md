---
name: add-statement-importer
description: Add a parser for a new bank statement format or format version (CSV, MT940, CAMT.053, Excel) to ledgerd's importer registry, with fixtures, tests and a registry entry.
---
# Skill: add a statement importer

Use when a ticket asks ledgerd to read a bank statement format it cannot read today, or a new version of one it can.
Each checkpoint ends with an artifact. Do not leave a checkpoint without producing it.

## 1. Scope
Restate the job in two sentences: bank, format, version, and which existing importer is closest.
Name what is out of scope (matching changes, posting changes). Artifact: a scope block.

## 2. Sample
Find the anonymised sample file attached to the ticket. If there is none, stop and file an interrupt asking for one.
Artifact: the sample's path, row count, and the first three data rows with amounts in pence.

## 3. Requirements
Write the acceptance criteria as checks: every row parses; amounts are Decimal pence; dates are the statement's
value date in the bank's timezone; the old format's importer and its test are untouched. Artifact: numbered list.

## 4. Failing test
Copy the closest existing test module, point it at the new fixture, and run it. It must fail because the parser does
not exist yet, not because of an import error. Artifact: the failing test output, one line.

## 5. Parser
Add one new module for this format version. Never edit or rename an existing registry key; add a new one.
Use `money.quantize()` for amounts. Artifact: the diff of the new module and the registry line.

## 6. Verify
Run `make test-fast` and `make typecheck`. Then run the parser over the full sample and compare the total against the
statement's closing balance. Artifact: the three results, and the balance check as two numbers.

## 7. Evidence
Fill in the PR template: Contract, the balance check, and "least sure about". Artifact: the PR description.

## References (open only when needed)
- references/format-quirks.md: known quirks per bank (date formats, sign conventions, header rows). Open at step 2.
- references/camt053.md: field mapping for CAMT.053 XML. Open only if the format is CAMT.053.
