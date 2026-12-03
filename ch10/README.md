# Chapter 10: Spec-Driven Development and Design

Standard library only, Python 3.10+. Everything is synthetic and deterministic (Kestrel Ledger and its customers are
fictional), so you get the book's output exactly. Amounts and TDS rules are simplified for teaching; not tax advice.

    python3 spec_compile.py                         # Listing 10.1: compile the Given/When/Then examples into tests
    IMPL=prose python3 -m unittest generated.test_spec   # run them against one implementation (prose|examples|final)
    python3 run_checks.py                           # Listing 10.2: examples + invariants on 2,000 generated cases
    python3 drift_check.py                          # linkage check on the real files (clean)
    python3 drift_demo.py                           # Listing 10.3: three ordinary changes, replayed on a temp copy
    python3 token_lint.py design/flows/upload.css design/flows/email.css design/flows/sample.css   # Listing 10.4
    python3 token_lint.py --tokens design/tokens_v3.3.json design/flows/email_v2.css

Files
- spec/matching_rules.feature   six rules in prose, ten worked examples in a constrained Given/When/Then form
- spec/decisions.md              decision specs D-01..D-06 (what the prose leaves open)
- spec/invariants.md             properties I-1..I-6 every result must satisfy
- model.py                       Customer, Invoice, Payment, Result (money is Decimal)
- impl/prose.py, impl/examples.py, impl/final.py
                                 three implementations of the rule layer, scripted to stand for what an agent returned
                                 from (1) the prose, (2) prose + examples, (3) the full spec stack. Not model output.
- spec_compile.py                the example compiler; an unknown sentence is an error, not a skip
- generated/test_spec.py         its output (regenerate; do not edit). Header records a hash per scenario.
- run_checks.py                  runs the examples and the invariants; writes checks_out.json (Figure 10.2)
- drift_check.py, drift_demo.py  spec-anchored linkage: stale/uncompiled/orphan scenarios, unexampled/untraced rules,
                                 dangling '# spec:' tags
- design/tokens.json (v3.2), design/tokens_v3.3.json, design/flows/*.css
                                 ledger-web's tokens and Sam's three prototype stylesheets (plus email_v2.css)
- token_lint.py                  raw colours, unknown tokens, off-scale values, fonts, WCAG 2.x AA contrast
- expected/                      the outputs printed in the book

- `ch10/formal_lab`: finite-state posting contract, requirement traceability, exhaustive Python model checking and four counterexample mutations; optional unexecuted TLA+ sources.

- `ch10/refinement_lab`: native Z3 SMT queries, concrete matcher refinement, separate data policy and AST dependency fitness; run `python -m unittest -v` and `python run_lab.py` in the lab directory. Native library needed for solver cases; optional Alloy source not executed.
