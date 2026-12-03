"""Kingman's formula against a simulated review queue (one reviewer).

Waiting time in a G/G/1 queue depends on utilisation and on variability,
not on averages alone. Review-time and arrival distributions here are
illustrative. Run: python3 variability.py
"""
import math
import random

N = 200_000          # changes simulated per scenario
MEAN_REVIEW = 1.0    # hours of reviewer time per change (mean)


def lognormal(rng, mean, cv2):
    """Lognormal draw with the given mean and squared coefficient of variation."""
    s2 = math.log(1 + cv2)
    return rng.lognormvariate(math.log(mean) - s2 / 2, math.sqrt(s2))


def gaps(rng, rate, batch):
    """Inter-arrival gaps; with batch > 1, changes arrive in bursts."""
    while True:
        yield rng.expovariate(rate / batch)
        for _ in range(batch - 1):
            yield 0.0


def simulate(rho, cs2, batch=1, seed=11):
    """Mean wait before review starts (Lindley recursion), plus measured ca2, cs2."""
    rng = random.Random(seed)
    g = gaps(rng, rho / MEAN_REVIEW, batch)
    w = total = 0.0
    a_s, a_ss, s_s, s_ss = 0.0, 0.0, 0.0, 0.0
    for _ in range(N):
        s = lognormal(rng, MEAN_REVIEW, cs2) if cs2 > 0 else MEAN_REVIEW
        a = next(g)
        total += w
        w = max(0.0, w + s - a)
        a_s += a; a_ss += a * a; s_s += s; s_ss += s * s
    def cv2(x, xx):
        m = x / N
        return (xx / N - m * m) / (m * m)
    return total / N, cv2(a_s, a_ss), cv2(s_s, s_ss)


def kingman(rho, ca2, cs2, tau=MEAN_REVIEW):
    return rho / (1 - rho) * (ca2 + cs2) / 2 * tau


SCENARIOS = [
    ("random arrivals, even PRs",  1, 0.25),
    ("random arrivals, M/M/1",     1, 1.0),
    ("random arrivals, mixed PRs", 1, 4.0),
    ("agent bursts of 5, mixed",   5, 4.0),
]


def main():
    print(f"{'scenario':<28} {'rho':>4} {'ca2':>5} {'cs2':>5} "
          f"{'sim wait h':>10} {'Kingman h':>10}")
    for rho in (0.6, 0.8, 0.9):
        for name, batch, cs2 in SCENARIOS:
            sim, ca2, cs2m = simulate(rho, cs2, batch)
            print(f"{name:<28} {rho:>4} {ca2:>5.2f} {cs2m:>5.2f} "
                  f"{sim:>10.2f} {kingman(rho, ca2, cs2m):>10.2f}")
        print()


if __name__ == "__main__":
    main()
