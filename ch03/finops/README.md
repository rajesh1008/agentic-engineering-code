# Lab 3F — AI FinOps and the unit economics of agentic delivery (Chapter 3)

Book sections: Chapter 3, "AI FinOps: the discipline behind the bill", "The mathematics of cost per accepted
change" (Listing 3.9, Figures 3.5–3.7, Tables 3.1–3.5) and "When the bill misbehaves".

## Learning objectives
- Derive and use the expected cost of one **accepted** change with up to *r* agent attempts and a human fallback:
  E[cost] = c (1 − (1 − q)^r) / q + (1 − q)^r C.
- Show that, for independent attempts, the retry cap changes *how much* delegation saves but never *whether* it
  saves: E[cost] − C = (1 − (1 − q)^r)(c/q − C), so the break-even is q* = c/C for every r.
- Use the Beta model from Chapter 2 to derive a retry stopping rule: try again after k failures only while
  a/(a + b + k) ≥ c/C.
- Compute the mean and variance of monthly agent spend as a compound sum
  (E[S] = E[N]E[X], Var[S] = E[N]Var[X] + Var[N]E[X]²) and see why bursty volume, not token price, sets the tail.
- Set per-class budgets, per-attempt caps and showback allocations, and reason about the rebound (Jevons) effect.

## Prerequisites and installation
Python 3.10+. The lab is standard library only. The tests need `pytest` and `hypothesis`:

    python3 -m venv .venv && . .venv/bin/activate && pip install pytest hypothesis

## Architecture
`unit_economics.py` has five parts, each a closed form checked by a seeded simulation or a brute-force sum:
1. `attempts_series`, `cost_per_accepted`, `break_even_q` — independent attempts with a human fallback.
2. `beta_params`, `p_first_k_fail`, `posterior_q`, `cost_per_accepted_beta`, `optimal_attempts`,
   `simulate_beta_retries` — attempts that share one task-level success rate.
3. `lognormal_*`, `compound_moments`, `simulate_month`, `capped_mean` — the distribution of spend.
4. `TaskClass`, `KESTREL_CLASSES`, `class_report`, `showback` — budgets per task class.
5. `rebound_spend` — constant-elasticity demand and the Jevons condition.

## Run
    python3 unit_economics.py        # prints the output shown in Listing 3.9 (see expected_output.txt)
    python3 -m pytest -q             # 15 tests, including Hypothesis property tests

## Expected output
`expected_output.txt`. All simulated numbers depend only on fixed seeds, so they are reproducible.

## Configuration
Edit `KESTREL_CLASSES` (attempts per month, token median and geometric SD per attempt, human minutes per attempt,
mean acceptance, Beta concentration, cost of doing the change by hand), `ENG_PER_MIN` and `RETRY_CEILING`.

## Failure scenarios to try
- Set the money-path concentration to 50: the stopping rule allows many retries, because attempts look independent.
  Set it to 2: one attempt, then a person. Compare `cost_per_accepted_beta` at r = 3 with the hand cost.
- Set `overdispersion=4` in `simulate_month`: the monthly p95 moves far more than halving the token price would.
- Pass a tagged total larger than the invoice to `showback`: `ValueError` (your allocation keys double count).
- Probabilities outside [0, 1], a mean of exactly 0 or 1 for the Beta, a non-positive cap: `ValueError`.

## Troubleshooting
- `ModuleNotFoundError: hypothesis`: install the test dependencies above.
- Simulated values differ from the book in the last digit: check that you did not change a seed or sample size.

## Exercises
See "Exercises: unit economics by hand" in Chapter 3 and "Try It Yourself" items 12 to 16.

## Production limitations
Every rate is illustrative, not a measurement. Real acceptance rates and their spread must be measured per task
class (Chapter 20). A lognormal is a convenient model of per-attempt cost, not a law; check your own tail. The
stopping rule assumes the cost of an attempt and of the human fallback are known and constant, and it ignores
the cost of delay (Listing 3.6), which favors the faster route.

## Security considerations
None at runtime: no network, no file writes, no model calls. In production, the allocation keys that feed
`showback` (team, task class, unit of work) are metadata on model calls; keep secrets and customer data out of them.
