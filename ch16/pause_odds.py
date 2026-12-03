"""How often the half-failed pause fires (Chapter 16, Under the Hood box).

v1 pauses once at least PAUSE_MIN_RUNS runs have happened and failures are more than half.
Exact probabilities by enumeration, for a night of up to 12 runs where each run fails
independently with probability p, ignoring the budget (which only shortens nights).
Run: python3 pause_odds.py
"""
from functools import lru_cache
from depbot import PAUSE_MIN_RUNS, FAIL_COST

MAX_RUNS = 12

def odds(p, min_runs=PAUSE_MIN_RUNS):
    @lru_cache(None)
    def go(runs, fails):
        """Returns (P(pause), expected runs, expected failing runs) from this state."""
        if runs >= min_runs and 2 * fails > runs: return 1.0, runs, fails
        if runs == MAX_RUNS: return 0.0, runs, fails
        a = go(runs + 1, fails + 1); b = go(runs + 1, fails)
        return tuple(p * x + (1 - p) * y for x, y in zip(a, b))
    return go(0, 0)

if __name__ == "__main__":
    print(f"pause after >= {PAUSE_MIN_RUNS} runs when failures > half; up to {MAX_RUNS} runs a night")
    print(" failure rate per run   P(pause)   expected runs   expected failed runs   £ on failures")
    for p in (0.05, 0.10, 0.20, 0.30, 0.50, 0.90, 1.00):
        pz, r, f = odds(p)
        print(f" {p:>20.2f} {pz:>10.4f} {r:>15.2f} {f:>21.2f} {f * FAIL_COST:>15.2f}")
    print("\nwith no minimum (pause as soon as failures > half):")
    for p in (0.05, 0.10, 0.20):
        print(f" {p:>20.2f} {odds(p, 1)[0]:>10.4f}")
