# Chapter 10 — Refinement, relational constraints and architecture fitness

This lab complements (and does not replace) `../formal_lab`. The examples are synthetic. It executes real Z3 SMT-LIB queries through the native C API, checks the existing matching implementation against an integer decision table, and exercises a separate Python policy and a syntactic dependency fitness function. No model calls, real payments, or network requests.

## Reproduce

Python 3.10+ and the trusted native Z3 shared library discoverable as `ctypes.util.find_library('z3')` are required for all results. The verified environment returned `4.13.3.0` from `Z3_get_full_version`. A normal installation of `z3-solver` need not make its bundled library discoverable to the system loader; consult the platform's package documentation. Do not download or load an unverified library. No Python solver binding is required here. Run from this directory, with the remainder of the chapter code intact:

```
python -m unittest -v
python run_lab.py
```

`run_lab.py` fails explicitly if Z3 is unavailable; the unit suite reports the solver cases as skipped, not passed. `expected.json` contains the measured output from the reference environment. Check status and replay witnesses rather than assuming different solver builds return the same satisfying assignment. The solver sets a five-second per-query timeout. Only fixed teaching formulas are supported: the native interface is not an untrusted SMT service or a hardened resource boundary.

- `solver.py` — 11 separate solver queries: 2 feasibility checks, 6 negated safety obligations, 3 intentionally weakened variants with satisfying witnesses. For the arithmetic queries, nonnegative pre-tax cents, positive invoice/payment, nonnegative tolerance, and fictional rates of 2 or 10 percent or no tax define the scope. The `Int` sort is mathematical, not a fixed-width machine integer. The two identity/tenant and two epoch values bound the relational query. Fencing is an abstract receiver predicate, not a distributed protocol implementation.
- `refinement.py` — independent integer decision table versus the existing `../impl/final.py` on 2,432 generated single-reference inputs; 0 mismatches. The same comparison detects 15 mismatches in the earlier scripted `../impl/examples.py`, including a half-up rounding boundary. These inputs are not every possible value, multi-invoice matching, malformed input, currency conversion, or live financial data. The solver checks a mathematical abstraction; it does not symbolically execute arbitrary Python or establish full refinement.
- `fitness.py`, `policy.json` — trusted-input, deny-by-default policy receipt and explicit two-file syntactic import inventory. One permitted and nine rejected policy fixtures; four forbidden import/call mutations detected. The policy digest identifies the bytes, not their signer or authorisation. Malformed policy raises; a host must deny on errors. Neither this policy nor the AST check enforces process isolation, network restrictions, authentication, receiver atomicity, transitive dependencies or arbitrary dynamic Python behaviour.
- `Approval.als` — illustrative relational counterpart, source only; Alloy was not installed or executed. The facts require the desired bindings and the assertions check their implication within a specified scope. Remove a fact deliberately and check the weakened model when Alloy is available. Existing TLA+ source in `../formal_lab` remains unexecuted here.
- `test_refinement.py` — independently expected status assertions, replay of solver witnesses, implementation comparisons, policy and fitness negative tests. `ADR-refinement.md` records the scope, owner roles, and gate evidence; actual release ownership must be independent of the implementing agent.
