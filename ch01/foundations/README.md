# Lab 1F — Reliable systems from unreliable components (Chapter 1)

Book sections: Chapter 1, "Deterministic and probabilistic parts of one system", "Reliable systems from unreliable
components" (Listing 1.4, Figure 1.7), "Delegation, autonomy and accountability".

## Learning objectives
- Derive and use P(escape) = E[e]E[m] + Cov(e, m) (Eckhardt and Lee, 1985) for a generator and its verifiers.
- See why a same-family reviewer agent is closer to a second copy of the author than to an independent check.
- Quantify how much majority voting gains when failures are, and are not, independent (Knight and Leveson, 1986).
- Write a delegation rule that assigns autonomy levels (Feng, McDonald and Zhang, 2025) from measurable facts.

## Prerequisites and installation
Python 3.10+. The lab itself is standard library only. The tests need `pytest` and `hypothesis`:

    python3 -m venv .venv && . .venv/bin/activate && pip install pytest hypothesis

## Architecture
`reliability_foundations.py` has three independent parts: `escape()`/`naive_escape()`/`covariance_gap()` (closed
forms) with `simulate_escape()` (seeded Monte Carlo); `majority_correct()`/`majority_mixture()` (binomial voting);
`autonomy()` (a transparent rule over `TaskClass` facts). `KESTREL_CLASSES` and `KESTREL_TASKS` hold the chapter's
illustrative inputs.

## Run
    python3 reliability_foundations.py        # prints the output shown in Listing 1.4 (see expected_output.txt)
    python3 -m pytest -q                      # 12 tests, including Hypothesis property tests

## Expected output
`expected_output.txt`. The simulated column depends only on the fixed seed, so it is reproducible.

## Configuration
Edit `KESTREL_CLASSES` (difficulty classes: weight, generator error, per-verifier miss rates) and `KESTREL_TASKS`
(escape probability, loss, reversibility, independent verifier, clear spec). `autonomy()` takes `loss_budget`.

## Failure scenarios to try
- Weights that do not sum to 1, or probabilities outside [0, 1]: `ValueError`.
- An even number of voters: `ValueError` (ties are undefined).
- Set every class's miss rates equal: the covariance term vanishes and naive == exact.

## Troubleshooting
- `ModuleNotFoundError: hypothesis`: install the test dependencies above.
- Simulated values differ from the book in the third decimal place: check you did not change the seed or `n`.

## Exercises
See "Try It Yourself" in Chapter 1, items 8 to 11.

## Production limitations
All rates are illustrative, not measurements. Real covariance must be measured per task class with seeded defects
(Chapters 20 and 21). Two difficulty classes are a deliberate simplification; real difficulty is continuous.

## Security considerations
None at runtime: no network, no file writes, no model calls.
