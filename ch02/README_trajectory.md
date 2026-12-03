# Lab 2T — Trajectory reliability beyond independence (Chapter 2)

Book section: Chapter 2, "Reliability compounds" → "Beyond independence: a fuller model of a trajectory"
(Listing 2.4, Figure 2.3).

## Learning objectives
- Compute whole-run success when step success varies by task (Beta moments) and explain the Jensen effect.
- Separate silent failures from escalations, and see how checker catch rate and retry contamination move each.
- Compute the expected cost of long runs with and without checkpoints; estimate an interval with Young's formula.
- Bound residual inconsistency after failures that follow external effects (saga compensation).

## Prerequisites and installation
Python 3.10+, standard library only for the lab; `pip install pytest hypothesis` for the tests.

## Run
    python3 trajectory_reliability.py         # output in expected_trajectory_reliability.txt
    python3 -m pytest -q test_trajectory_reliability.py   # 13 tests, Hypothesis property tests included

## Architecture
Four pure functions with closed forms (`correlated_chain`, `chain_outcomes`, `expected_steps`,
`residual_inconsistency`) and three seeded simulators that check them. `compounding.py` (Listing 2.3) is unchanged and
its checker column is reproduced exactly by `chain_outcomes(0.95, 0.8, 1, n)`.

## Failure scenarios and troubleshooting
- Extremely small crash rates: `expected_steps` uses `expm1`/`log1p` for numerical stability (a property test found
  the naive formula failing at h ≈ 1e-313).
- Simulations differ slightly from closed forms; tests allow four standard errors.

## Exercises
Chapter 2, "Try It Yourself", the last three items.

## Production limitations
Parameters are illustrative. Real step success, catch rates and retry success must be measured (Chapter 20). The
Markov model treats a detected failure on a silently corrupted run as an escalation, which is optimistic if later
checks cannot see the earlier corruption.

## Security considerations
None at runtime: no network, no file writes, no model calls.
