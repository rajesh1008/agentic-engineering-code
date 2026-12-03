---
name: workflow-skill
description: Runs the <n>-step <workflow name> with a validated plan file before any change is applied. Use when the user asks to <bulk or destructive action> or when more than <k> items change at once.
---

# <Workflow name>

Copy this checklist into your reply and tick each item as you go:

- [ ] 1. Gather: collect the inputs into `plan.json` (shape: see Step 2).
- [ ] 2. Plan: write every intended change to `plan.json`; change nothing yet.
- [ ] 3. Validate: run `python3 scripts/validate.py plan.json`. If it reports errors, fix the plan and run it again.
- [ ] 4. Execute: run the apply step only when validation prints `OK`.
- [ ] 5. Verify: re-run validation against the result and paste its output.

Never edit the target directly. The plan file is the only path to a change.
