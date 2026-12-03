---
name: investigate-rematch
description: Investigate why the matching engine paired, failed to pair, or re-paired a statement line and an invoice; reproduce with the rematch tool in read-only mode before proposing any change to tolerances or rules.
---
# Skill: investigate a rematch

Read-only until checkpoint 5. Every claim about the engine carries a file:line.

## 1. Reproduce
Run `python manage.py rematch --dry-run --line <id>` and save the trace. Artifact: the trace.

## 2. Locate
Find the rule in `ledgerd/matching/` that made the decision. Artifact: file:line and the rule's inputs.

## 3. Compare
Find two similar lines that matched correctly. Artifact: a three-row table of inputs and outcomes.

## 4. Hypothesis
One sentence. If it implicates `tolerances.py`, the fix needs a ticket naming the tolerance and the new value.

## 5. Proposal
A failing test that pins the wrong behaviour, then the smallest change. Two approvals on matching/.

## References
- references/engine-map.md: the order in which the engine's rules fire. Open at step 2.
