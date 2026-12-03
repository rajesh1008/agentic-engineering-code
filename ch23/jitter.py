"""Listing 23.2: why backoff needs jitter. N clients fail together at t=0 (a rate-limit trip) and retry against
a dependency that can admit CAP attempts per second; any attempt beyond CAP in a second is refused (429) and retried.
Prints, per policy, the median over 20 seeds of: seconds until every client has succeeded, total attempts, the
peak attempts in one second, and idle seconds before the last success (capacity wasted while clients slept)."""
import random
import statistics
from resilience import backoff

N, CAP, BASE, MAXCAP = 300, 20, 1.0, 32.0
POLICIES = ["fixed 2 s", "none", "equal", "full", "decorrelated"]


def run(policy, seed):
    rng = random.Random(seed)
    nxt = {c: 0.0 for c in range(N)}          # next attempt time per waiting client
    tries = {c: 0 for c in range(N)}
    prev = {c: BASE for c in range(N)}
    attempts, per_sec, t = 0, {}, 0
    while nxt:
        due = [c for c, at in nxt.items() if t <= at < t + 1]
        rng.shuffle(due)
        per_sec[t] = len(due); attempts += len(due)
        for i, c in enumerate(due):
            if i < CAP:
                del nxt[c]; continue                   # admitted and served
            tries[c] += 1
            if policy == "fixed 2 s":
                w = 2.0
            else:
                w = backoff(tries[c], BASE, MAXCAP, policy, rng, prev[c]); prev[c] = w
            nxt[c] = t + 1 + w
        t += 1
    idle = sum(1 for s in range(t) if per_sec.get(s, 0) < CAP)
    return t, attempts, max(v for k, v in per_sec.items() if k > 0), idle


if __name__ == "__main__":
    print(f"{N} clients refused together at t=0; dependency admits {CAP}/s; base {BASE:.0f} s, cap {MAXCAP:.0f} s; median of 20 seeds")
    print(f"{'policy':<14}{'done after (s)':>15}{'attempts':>10}{'peak/s after t=0':>18}{'seconds under capacity':>24}")
    for p in POLICIES:
        rows = [run(p, s) for s in range(20)]
        med = [statistics.median(r[i] for r in rows) for i in range(4)]
        print(f"{p:<14}{med[0]:>15.0f}{med[1]:>10.0f}{med[2]:>18.0f}{med[3]:>24.0f}")
    print(f"lower bound: {N / CAP:.0f} s and {N} attempts (every client admitted at the first chance)")
