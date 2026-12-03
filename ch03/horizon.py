"""Time horizons and what they mean for delegation. Standard library only.

A 50% time horizon H says: on tasks a skilled person needs H minutes for,
the agent succeeds about half the time. METR fits success against the log of
human task time with a logistic curve; we use that shape here with slope beta.
Run:  python3 horizon.py
"""
import math, random

def p_success(t, H, beta=1.0):
    """Logistic in log2(time): 0.5 at t == H, falling as tasks get longer."""
    return 1.0 / (1.0 + (t / H) ** beta)

def horizon_at(q, H, beta=1.0):
    """Task length at which success probability is q (e.g. the 80% horizon)."""
    return H * ((1 - q) / q) ** (1 / beta)

def delegation_cost(t, H, agent_min=6, review_min_per_hour=12, catch=0.9, beta=1.0):
    """Expected human minutes per *accepted* change when you delegate a task of
    length t minutes: each attempt costs a review; failed attempts are caught
    with probability `catch` and retried; uncaught failures escape."""
    p = p_success(t, H, beta)
    review = review_min_per_hour * max(t, 15) / 60 + 3     # reading scales with size
    # attempts until an accepted change: success, or an uncaught failure
    accept = p + (1 - p) * (1 - catch)
    attempts = 1 / accept
    escaped = (1 - p) * (1 - catch) / accept                 # share of accepted that are bad
    return attempts, attempts * (review + agent_min), escaped

if __name__ == "__main__":
    H = 120   # an illustrative 50% horizon of two hours
    print(f"Illustrative agent with a 50% horizon of {H} min (beta = 1)")
    print(f"  80% horizon = {horizon_at(0.8, H):.0f} min; 95% horizon = {horizon_at(0.95, H):.1f} min\n")
    print(f"{'task length':>12}{'p(success)':>12}{'attempts':>10}{'human min/accepted':>20}"
          f"{'by hand':>9}{'escaped':>9}")
    for t in (15, 30, 60, 120, 240, 480, 960):
        a, cost, esc = delegation_cost(t, H)
        print(f"{t:>9} min{p_success(t, H):>12.0%}{a:>10.2f}{cost:>20.0f}{t:>9}{esc:>9.1%}")

    print("\nDoubling every 7 months, from the same illustrative starting point:")
    for months in (0, 7, 14, 21, 28):
        h = H * 2 ** (months / 7)
        print(f"  +{months:>2} months: 50% horizon {h/60:5.1f} h, 80% horizon {horizon_at(0.8, h)/60:5.1f} h")

    # Repeated runs are not independent: tasks differ in difficulty.
    rng = random.Random(3)
    tasks = [rng.lognormvariate(0, 1.2) for _ in range(20000)]   # task-specific difficulty
    t, both, single = 120, 0, 0
    for d in tasks:
        p = p_success(t * d, H)
        single += p; both += p * p
    single /= len(tasks); both /= len(tasks)
    print(f"\nTwo runs on the same 2-hour tasks: single-run success {single:.0%}; "
          f"both succeed {both:.0%}; independence would predict {single*single:.0%}")
