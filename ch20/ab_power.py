"""Listing 20.8: can an online A/B test settle a small change to the dispute desk at Kestrel's volume?
Resolution-without-a-person rate around 0.62, a true lift of 3 points, about 400 disputes a month (illustrative,
in line with the desk's 1,140 sessions a quarter in 2029). Randomising by customer (so one customer never sees both
versions) is compared with randomising by dispute. 2,000 simulated three-month experiments per design.
Illustrative; seeded. Standard library only."""
import math, random, statistics

BASE, LIFT, PER_MONTH, MONTHS, SHARE = 0.62, 0.03, 400, 3, 0.5
CUSTOMERS = 120


def n_per_arm(p, d, z_a=1.96, z_b=0.84):
    return math.ceil((z_a + z_b) ** 2 * 2 * p * (1 - p) / d ** 2)


def world(rnd):
    # customers differ: a few large ones raise most disputes, and each has its own resolution rate
    weights = [rnd.paretovariate(1.3) for _ in range(CUSTOMERS)]
    rates = [min(0.95, max(0.2, rnd.gauss(BASE, 0.12))) for _ in range(CUSTOMERS)]
    return weights, rates


def experiment(rnd, by):
    weights, rates = world(rnd)
    arm_of = {c: rnd.random() < SHARE for c in range(CUSTOMERS)}
    res = {True: [], False: []}
    for _ in range(PER_MONTH * MONTHS):
        c = rnd.choices(range(CUSTOMERS), weights)[0]
        arm = arm_of[c] if by == "customer" else rnd.random() < SHARE
        res[arm].append(rnd.random() < rates[c] + (LIFT if arm else 0))
    a, b = res[True], res[False]
    d = sum(a) / len(a) - sum(b) / len(b)
    se = math.sqrt(statistics.pvariance(a) / len(a) + statistics.pvariance(b) / len(b))
    return d, d - 1.96 * se, d + 1.96 * se


def main():
    n = n_per_arm(BASE, LIFT)
    print(f"disputes per arm for 80% power at {LIFT:.0%} lift on {BASE:.0%}: {n:,} "
          f"(~{2 * n / PER_MONTH:.0f} months of all traffic)\n")
    print(f"{'randomise by':14}{'mean diff':>10}{'sd of diff':>11}{'CI above 0':>15}{'wrong sign':>11}{'naive CI covers truth':>23}")
    for by in ("dispute", "customer"):
        rnd = random.Random(529)
        runs = [experiment(rnd, by) for _ in range(2000)]
        ds = [r[0] for r in runs]
        sig = sum(r[1] > 0 for r in runs) / len(runs)
        wrong = sum(r[0] < 0 for r in runs) / len(runs)
        cover = sum(r[1] <= LIFT <= r[2] for r in runs) / len(runs)
        print(f"{by:14}{statistics.mean(ds):>+10.3f}{statistics.pstdev(ds):>11.3f}{sig:>15.0%}{wrong:>11.0%}{cover:>23.0%}")


if __name__ == "__main__":
    main()
