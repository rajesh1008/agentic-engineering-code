# Chapter 7: complete-path retrieval benchmark

**Learning objectives:** distinguish evidence recall from a correct universal claim, use an independent closure inventory, and compare four retrieval policies under an equal evidence-record budget.

Python 3.10+; standard library only. From this directory:

```
python retrieval_benchmark.py
python -m unittest -v
```

Compare stdout with `expected_output.txt`. The sixteen synthetic cases and the gold answers are in `fixtures()`. Eight contain one or two direct dependencies with known owners; eight require abstention. Every ranking sees only the current, approved, scoped projection. The same independent verifier consumes ranked IDs and the full authorised snapshot, checks an independently approved dependency inventory and rejects incomplete, stale or conflicting evidence. The synonym-expanded lexical baseline is a deterministic proxy, not an embedding model. Budget is record count, not model tokens. Mean evidence words excludes verifier work and inventory size.

Troubleshooting: ensure the current working directory is this lab; stale or partial inventories are expected to return `None`. Test removal of a dependency edge separately from removal of its ownership edge. A complete path for one branch cannot prove that all branches are complete. Increase distractor counts, introduce synonyms not in the dictionary, vary the budget and compare complete-answer rates. Add a new negative fixture with a stale snapshot or unauthorised inventory, then confirm every strategy abstains. For real deployment, replace the toy snapshot with authenticated bitemporal evidence and an independently certified closure inventory sharing a commit epoch; enforce authorisation before retrieval and recheck before disclosure. This lab does not implement a real database, embedding service, security boundary, or production latency measurement. See Chapter 7, “Completeness is a property of a question”.
