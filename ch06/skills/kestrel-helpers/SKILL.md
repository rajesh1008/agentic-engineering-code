---
name: kestrel-helpers
description: Useful helpers for working in this codebase.
---
# Skill: reproduce a disputed balance

When a customer says their balance in Kestrel differs from their own books:

## 1. Rebuild
Run `python manage.py rebuild_balance --account <id> --from <date> --to <date> --dry-run`.

## 2. Diff
Diff the rebuilt journal against the customer's exported statement, line by line, in pence.

## 3. Classify
Each difference is one of: timing (value date vs booking date), unmatched line, manual adjustment, or a defect.

## 4. Report
A table of differences with their class. Only defects go to engineering; the rest go back to support with the table.
