"""Listing 29.7: did the ladder work? Reading three before-and-after numbers with the uncertainty they carry.

Kestrel's illustrative 2031 follow-up (Chapter 29, 'What Kestrel changed'): approvals made in under a third of the
approver's median fell to under 3 per cent; merged changes per week fell about 6 per cent from the first quarter's
peak; escaped defects from agent changes fell from 9 (H1) to 6 (H2). The weekly series and approval counts below
are synthetic (seed 1031) and chosen to match those statements; the tests are real.
Standard library only."""
import math
import random


def binom_two_sided(k, n, p=0.5):
    pk = math.comb(n, k) * p ** k * (1 - p) ** (n - k)
    return min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)
                        if math.comb(n, i) * p ** i * (1 - p) ** (n - i) <= pk + 1e-12))


def weekly(seed=1031):
    rng = random.Random(seed)
    q1 = [round(rng.gauss(495, 34)) for _ in range(13)]
    q2 = [round(rng.gauss(486, 34)) for _ in range(13)]
    h2 = [round(rng.gauss(466, 34)) for _ in range(26)]
    return q1, q2, h2


def boot_diff(a, b, reps=4000, seed=7):
    rng = random.Random(seed)
    out = sorted(sum(rng.choice(b) for _ in b) / len(b) - sum(rng.choice(a) for _ in a) / len(a) for _ in range(reps))
    return out[int(0.025 * reps)], out[int(0.975 * reps) - 1]


def two_prop(x1, n1, x2, n2):
    p1, p2 = x1 / n1, x2 / n2
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return p2 - p1, p2 - p1 - 1.96 * se, p2 - p1 + 1.96 * se


def power_poisson(rate_before, ratio, halves, sims=4000, seed=3):
    """Chance an exact conditional test at 0.05 sees a fall from rate_before to rate_before*ratio per half-year."""
    rng = random.Random(seed)

    def pois(lam):
        k, p, L = 0, 1.0, math.exp(-lam)
        while True:
            p *= rng.random()
            if p <= L:
                return k
            k += 1
    hits = 0
    for _ in range(sims):
        a = sum(pois(rate_before) for _ in range(halves))
        b = sum(pois(rate_before * ratio) for _ in range(halves))
        hits += a + b > 0 and b < a and binom_two_sided(b, a + b) < 0.05
    return hits / sims


if __name__ == "__main__":
    print("1. escaped defects from agent changes: H1 9, H2 6")
    p = binom_two_sided(6, 15)
    print(f"   exact conditional test (equal exposure): p = {p:.2f}; a fall this size happens by chance often")
    for halves in (1, 2, 4, 8):
        print(f"   power to see a one-third fall at this rate with {halves} half-year(s) each side: "
              f"{power_poisson(9, 2 / 3, halves):.0%}")
    q1, q2, h2 = weekly()
    m1, m2 = sum(q1) / 13, sum(h2) / 26
    lo, hi = boot_diff(q1, h2)
    print(f"\n2. merged changes per week: Q1 mean {m1:.1f}, H2 mean {m2:.1f} ({(m2 - m1) / m1:+.1%})")
    print(f"   bootstrap 95% interval for the difference: {lo:+.1f} to {hi:+.1f} per week "
          f"({lo / m1:+.1%} to {hi / m1:+.1%})")
    x1, n1, x2, n2 = 441, 6208, 158, 6036
    d, dlo, dhi = two_prop(x1, n1, x2, n2)
    print(f"\n3. fast approvals (under a third of the approver's median): H1 {x1}/{n1} ({x1 / n1:.1%}), "
          f"H2 {x2}/{n2} ({x2 / n2:.1%})")
    print(f"   difference {d:+.1%}, 95% interval {dlo:+.1%} to {dhi:+.1%}")
    print("\n4. what else changed in the same window (from the decisions log): limits held by kflow (28 Apr),"
          "\n   review rotation (14 Apr), decisions into contracts (12 May), review windows (June), the ladder (30 May)")
