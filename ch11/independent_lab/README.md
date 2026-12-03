# Independent matching verification and mutation experiment (Chapter 11)

Learning objective: distinguish a green test suite from a sensitive one, use an independently expressed integer oracle and invariants, and preserve a negative-control result rather than tune it retrospectively.

Requires Python 3.10+ and the unchanged companion Chapter 10 `model.py`, `impl/final.py`, and `generated/test_spec.py`. No network, live model, payments or third-party libraries for the core experiment. From this directory:

```
python -m unittest -v
python lab.py
```

Compare the JSON to `expected.json`. Thirteen unittest tests cover the baseline, properties, finite and seeded cases, ambiguity, counterexample sensitivity and recorded report. The frozen experiment uses 3,379 independent cases, including 300 from seed 1101; 10 original public tests; and 12 fixed one-site mutations of the actual final implementation. The unmodified implementation passes both suites. Public detects 7; independent detects 11; their union detects 12. The independent suite misses gross-tax-basis mutation because its tax cases round to identical results. A targeted follow-up test catches it but does not alter the frozen measurement. The measured results are not performance or risk predictions for production. Repeated test executions are not additional independent data.

`lab.py` constructs inputs for the pure matcher, independently computes FIFO using prefix intervals, verifies allowed accounts/conservation and reversed-order equivalence, and invokes the actual original tests against each fixed source mutant in memory. `optional_hypothesis.py` is an optional strategy-driven pytest source example, not executed in the reference environment. After installing Hypothesis and pytest through a trusted package manager, use `python -m pytest optional_hypothesis.py`; missing packages are not passing tests. No claim of Hypothesis execution or automatic shrinking in the core experiment.

Domain: positive cash, distinct non-overlapping invoice IDs, a single customer and currency, zero or one named reference, positive balances. I-1 and I-3 in the original specification conflict for held positive cash; the oracle checks conservation only when not held and zero effects when held. Suspense accounting and multi-reference interpretation need owner decisions, not a change to the original requirements. No authentication, parser validation, posting service, concurrent mutation, production ledger, full fuzzing or sandbox. The mutation loader executes **only the fixed bundled trusted file** with the twelve reviewed replacements. Never point it at arbitrary model-generated or downloaded code. In production isolate candidate and mutation execution away from the release controller and protect independent tests and result evidence.

Troubleshooting: a missing mutation site means the candidate source changed; review the mutation catalogue rather than blindly adjusting it. Compare the exact counterexample before changing a rule. Keep the first comparison immutable. Exercise: add a third strategy for tax boundary inputs, a separate hold/suspense model and an independent consumer/provider contract; compare the additional results as a new experiment.
