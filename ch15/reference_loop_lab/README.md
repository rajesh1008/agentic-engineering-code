# Chapter 15 Reference Loop Laboratory (`ch15/reference_loop_lab`)

## Learning objectives

- Formalise the single-agent execution loop as a bounded state-transition system separating environment state $s_t$, agent belief state $z_t$, model proposals and harness execution authority.
- Enforce well-founded ranking descent ($\Phi_{t+1} \prec \Phi_t$) over steps, tokens, integer-pence cost and propagated monotonic deadlines with an explicit drain margin.
- Detect stale observations, invalid proposals, repeated ineffective actions and multi-plan semantic oscillation ($A \to B \to A$ and $A \to B \to C \to A$).
- Integrate a framework-independent loop directly with Chapter 9's SQLite recoverable harness kernel (`ch09/kernel_lab/kernel.py`) so uncertain external effects reconcile via authoritative receiver-side evidence rather than blind retries.
- Verify programmatically why observing repeated successful intermediate tool calls does not establish overall task completion.

## Problem statement

The baseline Chapter 15 scripts (`minimal_loop.py`, `kloop.py`, `three_tasks.py`) demonstrate basic step/token/cost bounds and test-output digestion on synthetic tickets. Production agent loops additionally face invalid proposals, out-of-band environment mutations (stale observations), multi-plan semantic oscillation, transient versus permanent tool failures, cooperative cancellation, tight deadlines requiring a drain margin and crash windows across external business commits. This laboratory builds a framework-independent reference loop that enforces all of those invariants while delegating durable effect admission and reconciliation to Chapter 9's existing SQLite kernel.

## Architecture

- **`ModelPolicy` (proposal port)**: receives only the harness-shaped observation view, belief entropy, remaining budget and adaptive reasoning tier (`high`, `medium`, `low`, `verify_only`). It cannot execute tools, alter budgets or certify completion.
- **`ReferenceLoopController` (execution authority)**: validates proposals against `ALLOWED_ACTIONS`, checks cancellation and pre-call bounds (`ResourceBudget`), asserts strict lexicographic descent of `ranking_tuple`, classifies tool failures (`RETRYABLE_TRANSIENT`, `NON_RETRYABLE_PERMANENT`, `UNKNOWN_EXTERNAL_EFFECT`), tracks plan oscillation and non-progress, and verifies `complete` claims exclusively via `LoopEnvironment.independent_verify()`.
- **`LoopEnvironment` + Chapter 9 `Harness` / `Ledger`**: imports `Intent`, `Ledger`, `Harness`, `FlatPort` and `InjectedCrash` directly from `ch09/kernel_lab/kernel.py` so external ledger commits and post-crash reconciliation share the same durable SQLite kernel without duplication.
- **`math_verify.py`**: programmatically checks every worked calculation in Chapter 15's mathematical section (POMDP Expected Information Gain, Bayesian intermediate-vs-final posterior, deadline cycle bound and blind-retry duplicate risk).

## Prerequisites and dependency versions

- Python 3.10+ standard library only (`dataclasses`, `enum`, `hashlib`, `json`, `math`, `pathlib`, `sqlite3`, `tempfile`, `unittest`).
- Tested on Python 3.15.2 (macOS) with zero third-party packages.
- Requires sibling directory `../../ch09/kernel_lab/kernel.py` from the companion code archive.

## Setup and execution

Run from `agentic-engineering-code/ch15/reference_loop_lab/`:

```bash
python3 math_verify.py
python3 -m unittest -v test_reference_loop
```

## Configuration

`ResourceBudget` configures `max_steps`, `max_tokens`, `max_cost_pence`, `deadline_ms` and `drain_margin_ms`. `LoopConfig` configures `max_invalid_proposals`, `max_false_completions`, `max_transient_retries`, `base_backoff_ms`, `max_ineffective_repeats` and `oscillation_cycle_threshold`. No environment variables, API keys or network endpoints are required.

## Independent acceptance predicates

`LoopEnvironment.independent_verify()` never inspects the model's self-reported completion summary or intermediate tool success counters. It requires:

1. Authoritative unit test state passing (`unit_tests_passing == True`).
2. Required migration artefact present (`migration_present == True` when required).
3. Exact row match in the separate Chapter 9 SQLite `Ledger` database (`ledger.read(intent.key) == (tenant, invoice, pence, digest(asdict(intent)))`) when a business effect is required.

`ReferenceLoopController` additionally asserts as a hard safety invariant that `Disposition.VERIFIED_DONE` can never be returned unless `independent_verify().passed` is `True`.

## Expected outputs

- `python3 math_verify.py` prints verified numerical results: `prior_entropy_bits: 2.0`, `eig_truncated_bits: 0.0`, `eig_coarse_bits: 1.0`, `eig_digested_bits: 2.0`, `post_after_5_tool_successes: 0.5`, `post_after_repeated_same_suite: 0.5`, `post_after_independent_oracle: 0.98`, `effective_window_s: 1440.0`, `max_full_cycles_before_drain: 32.0`, `p_duplicate_blind_retry: 0.315`.
- `python3 -m unittest -v test_reference_loop` executes 18 unit and integration tests with 0 failures and 0 skipped tests.

## Demonstrated failure cases

1. False completion after 3 passing intermediate tool calls (`test_02`).
2. Repeated ineffective actions on unchanged workspace state (`test_03`).
3. Two-plan and three-plan semantic oscillation (`test_04`, `test_05`).
4. Stale observation epoch blocking commit (`test_06`).
5. Invalid / unauthorised model proposals rejected before dispatch (`test_07`).
6. Transient failure recovery and retry exhaustion (`test_08`).
7. Non-retryable 403 policy failure halting with zero retries (`test_09`).
8. Pre-call step, token and integer-pence cost ceiling enforcement (`test_10`).
9. Propagated deadline stopping before drain margin (`test_11`).
10. Cooperative cancellation preventing external ledger write (`test_12`).
11. Crash after external ledger commit reconciling to `VERIFIED_DONE` with 1 row (`test_13`).
12. Crash before external ledger commit holding in `UNKNOWN_EFFECT_HELD` without blind retry (`test_14`).
13. Weakened oracle negative control demonstrating false acceptance (`test_16`).

## Troubleshooting guidance

- If `ModuleNotFoundError: No module named 'kernel'` appears, confirm that `ch09/kernel_lab/kernel.py` exists at the repository-relative path `../../ch09/kernel_lab/kernel.py`.
- All tests use `TemporaryDirectory()` for SQLite files; no stale `.db` files are left in the working tree.

## Practical exercises

1. Add a fourth plan cycle (`A -> B -> C -> D -> A -> B -> C -> D`) and verify `_has_plan_oscillation` catches it.
2. Inject a negative-control bug into `ResourceBudget.check_before_model` that checks *after* `charge_model` instead of before, and verify `test_10` fails immediately.
3. Extend `LoopEnvironment` with a non-idempotent legacy receiver and show why `FailureClass.UNKNOWN_EXTERNAL_EFFECT` requires human escalation rather than automated replay.

## Production limitations and security considerations

- All model policies are deterministic offline test doubles (`ScriptedPolicy`); this laboratory verifies loop control invariants, not live LLM reasoning accuracy.
- `MonotonicClock` is an injectable deterministic clock; production deployments must use `time.monotonic_ns()` and wire-level relative timeout propagation (such as `grpc-timeout`) to avoid cross-host wall-clock skew.
- SQLite `Harness` and `Ledger` run in local temporary files on one host; distributed multi-worker locking, fencing tokens and real cryptographic principal authentication belong to Chapters 17, 18 and 27.
- Proposal validation enforces a closed schema allowlist (`ALLOWED_ACTIONS`) and rejects arbitrary shell or unknown tool invocations before dispatch, but real production harnesses must pair this with OS-level sandboxing (Chapter 12) and signed policy admission.

## Relevant book-section references

- Chapter 15, *The Agent Loop as a Bounded State-Transition System* (`EPUB/text/ch021.xhtml`).
- Chapter 9, *Anatomy of a Harness* (`ch09/kernel_lab/kernel.py`).
- Chapter 16, *Loop Engineering* (outer-loop scheduling over bounded inner runs).
- Chapter 17, *Long-Running and Background Agents* (durable workflows across hours or days).
