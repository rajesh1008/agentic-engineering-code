# Formal posting contract

Run with Python 3.10+ (standard library):

    python -m unittest -v
    python model_check.py

Compare stdout with `expected.json`. The finite-state model explores all reachable
states of two labelled unit-cost operations, capacity 1 or 2, one revocation and
atomic receiver admission/commit. No actual external service, clock, database,
LLM, distributed scheduler or production authorisation is invoked. It is not a
verification of the existing implementation. A committed effect consumes its
reservation permanently for this accounting window. Cancel before dispatch
releases the reservation. Revocation cannot undo a previous effect. Unknown
requests retain the reservation; a separate operational resolution policy is
needed. The model deliberately exposes nonterminal dead ends; no liveness or
fairness proof is claimed. The four controlled mutants introduce individual
contract violations. Shortest traces are shortest by edge count, not elapsed time.

`requirements.json` is the traceability ledger. The validator checks identifiers
and the tests check named test methods; neither proves the prose is correct.
`Posting.tla` and `Posting.cfg` express the safe model in TLA+; they are supplied
as unexecuted source for independent review. If TLC is available, run
`java -cp /path/to/tla2tools.jar tlc2.TLC -config Posting.cfg Posting.tla`.
The TLA+ version has stuttering enabled and deadlock checking disabled explicitly;
this configuration checks safety only. Do not treat source presence as a TLC pass.
