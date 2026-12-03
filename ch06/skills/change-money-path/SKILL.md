---
name: change-money-path
description: Change code that computes, rounds, posts or reverses money amounts in ledgerd/posting or ledgerd/money.py; enforces Decimal pence, single rounding, idempotent posting and a reconciliation regression run.
---
# Skill: change a money path

## 1. Scope and contract
Money paths always get an intent contract. Name the amounts that change and the ones that must not.

## 2. Invariants
Amounts are Decimal; round once per line with `money.quantize()`; posted lines are immutable; postings are idempotent
on the business key. Artifact: the invariants this change could break, by name.

## 3. Failing test
Pin the current amount for three real (anonymised) invoices, including one with VAT and one with a credit note.

## 4. Change
Smallest diff. No new money library: `ledgerd/money.py` is the only one (ADR-0004).

## 5. Reconciliation regression
Run Priyanka's reconciliation suite over the 1,140 anonymised statements. Any difference of even 1p is a failure.
Artifact: the suite summary.

## 6. Evidence
Two approvals. PR names every amount that changed and why.
