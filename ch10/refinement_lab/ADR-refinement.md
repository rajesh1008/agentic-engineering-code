# ADR-K10-02 — Separate specification, executable acceptance and runtime enforcement

Status: accepted for the synthetic teaching fixture only.

Context: the implementing agent may change the matcher, but it must not redefine what a successful match means. The approval service and ledger also have independent state; a lease or an earlier approval is not sufficient evidence of current authority.

Decision: use integer minor units as the specification model, retain Decimal in the implementation, separate financial decisions from posting, and admit operations through current receiver-owned policy and effect checks. Use solver counterexamples as test inputs. Keep architecture policy outside the agent-controlled implementation. In an actual organisation the finance owner signs off on arithmetic/precedence, the security owner on authority and revocation, the platform owner on dependency and runtime boundaries, and a separate verifier on release evidence.

| Requirement | Independent evidence | Residual gap |
|---|---|---|
| I-1 conservation | `SolverTests.test_conservation`, `ConcreteTests.test_finite_refinement` | multiple allocations and exceptional input |
| I-2 settlement bound | `SolverTests.test_no_over_settlement`, finite concrete comparison | posting transaction and concurrent effects |
| D-03/D-05 rounding and precedence | `SolverTests.test_precedence_mutant_replay`, `ConcreteTests.test_half_up_and_precedence`, earlier implementation negative control | other currencies, rates and applicable real law |
| R-AUTH tenant/operation/epoch binding | solver binding, stale epoch and mutant tests; independent Python policy cases | authenticated identities, approval issuer, current authoritative state |
| R-FENCE receiver epoch | `SolverTests.test_fence`, `SolverTests.test_lease_only_mutant` | atomic receiver enforcement, monotonic allocation and crash recovery |
| K10-FIT direct imports | `FitnessTests.test_real_files`, `test_mutants`, `test_missing_not_pass` | transitive and dynamic behaviour, runtime isolation |

Alternatives: rely solely on generated example tests (misses rounding boundaries), rely solely on an SMT proof (does not establish implementation correspondence), or rely solely on a static architecture lint (not a security boundary). All three are useful at different levels and none is sufficient by itself.

Consequences: a change to the decision table or solver assumptions requires domain review; the implementation may be changed without changing the requirement. CI records both model feasibility and negated-property status, native solver version, concrete case count and mismatches, negative controls, and explicit missing-tool skips. Production release additionally needs a pinned toolchain, trusted policy provenance, identity and receiver transactions, and evidence from integration and failure injection. A skipped required gate is not a release pass.
