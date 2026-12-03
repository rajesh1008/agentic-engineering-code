---
name: posting-bulk-adjustments
description: Posts a batch of ledger adjustments (write-offs, re-matches, fee corrections) through a validated, idempotent plan file. Use when more than five adjustments must be posted at once, when the user mentions month-end clean-up or bulk re-match, or when a spreadsheet of corrections arrives from finance.
metadata:
  owner: ledger-platform
  reviewed: "2026-12"
---

# Posting bulk adjustments

Copy this checklist into your reply and tick each item:

- [ ] 1. Build `plan.json` from the request, using the shape in `assets/plan-template.json`. Post nothing.
- [ ] 2. Run `python3 scripts/validate_plan.py plan.json ledger.json`. It must print `OK`.
      If it prints errors, fix the plan and run it again. Never edit the ledger to make a plan pass.
- [ ] 3. Run `python3 scripts/apply_plan.py plan.json ledger.json` and paste its summary.
- [ ] 4. Run step 3 a second time and confirm it reports `0 posted`. That proves the batch is idempotent.

Rules for amounts, signs and reason codes are in `references/adjustment-rules.md`. Read it before step 1
if any adjustment is a write-off or crosses a VAT period.
