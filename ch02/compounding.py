"""Reliability compounds across chained steps (Listing 2.3). Closed form plus a seeded simulation."""
import random

def chain(p, n):
    return p ** n

def with_checker(p, n, catch=0.8, retries=1):
    # a step fails only if it errs, and the checker misses it or every retry also errs
    step_fail = (1 - p)
    for _ in range(retries):
        step_fail = step_fail * ((1 - catch) + catch * (1 - p))
    return (1 - step_fail) ** n

def simulate(p, n, catch=0.8, retries=1, trials=20000, seed=11):
    rng, ok = random.Random(seed), 0
    for _ in range(trials):
        good = True
        for _ in range(n):
            err = rng.random() > p
            tries = 0
            while err and tries < retries and rng.random() < catch:
                err = rng.random() > p
                tries += 1
            if err:
                good = False
                break
        ok += good
    return ok / trials

print(f"{'steps':>5}  {'p=0.99':>6}  {'p=0.95':>6}  {'0.95+checker':>12}")
for n in (1, 5, 10, 20, 50):
    print(f"{n:>5}  {chain(0.99, n):6.3f}  {chain(0.95, n):6.3f}  {with_checker(0.95, n):6.3f} (sim {simulate(0.95, n):.3f})")
print(f"0.99**10 = {0.99 ** 10:.3f}")
