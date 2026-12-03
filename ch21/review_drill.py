"""Listing 21.7: measuring review with seeded defects (a review drill), and how much a small drill can tell you.

SYNTHETIC. A drill copies a real, already-merged pull request into the sandbox, plants one known defect in it,
and sends it through the normal queue, marked so it can never merge. The catch probabilities below are an
ASSUMPTION used to generate the drill log; the point of the listing is the measurement, not the numbers.
    python3 review_drill.py      # prints the drill table and writes drill_out.json for Figure 21.4
"""
import json, math, os, random
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
ASSUME = {  # defect class: (P(owner catches), P(reviewer agent catches)) for one drill
    "deleted condition":    (0.55, 0.80),
    "changed default":      (0.45, 0.85),
    "unscoped lookup":      (0.60, 0.50),
    "date boundary":        (0.50, 0.55),
    "rounding":             (0.40, 0.45),
    "test pins current bug": (0.25, 0.20),
}
DRILLS_PER_CLASS = 12
SHARED = 0.5  # correlation of a per-drill difficulty both reviewers feel; 0 = independent misses


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def drill(seed=1470, per_class=DRILLS_PER_CLASS, shared=SHARED):
    rng = random.Random(seed)
    log = []
    for cls, (ph, pa) in ASSUME.items():
        for i in range(per_class):
            hard = rng.gauss(0, 1)  # this drill's difficulty, felt by both
            def caught(p):
                z = math.sqrt(shared) * hard + math.sqrt(1 - shared) * rng.gauss(0, 1)
                return NormalDist().cdf(z) < p  # keeps each reviewer's own catch rate at p
            log.append({"class": cls, "owner": caught(ph), "agent": caught(pa)})
    return log


def table(log):
    rows = []
    for cls in ASSUME:
        r = [d for d in log if d["class"] == cls]
        n = len(r)
        o = sum(d["owner"] for d in r); a = sum(d["agent"] for d in r)
        e = sum(d["owner"] or d["agent"] for d in r)
        rows.append({"class": cls, "n": n, "owner": wilson(o, n), "agent": wilson(a, n), "either": wilson(e, n),
                     "k": (o, a, e), "both_missed": n - e})
    return rows


def drills_for(halfwidth, p=0.5, z=1.96):
    return math.ceil(z * z * p * (1 - p) / halfwidth ** 2)


def main():
    log = drill()
    rows = table(log)
    print(f"review drill, SYNTHETIC log: {len(log)} seeded defects, {DRILLS_PER_CLASS} per class, shared difficulty {SHARED}")
    print(f"  {'defect class':22} {'owner':>14} {'reviewer agent':>16} {'either':>14}  both missed")
    for r in rows:
        f = lambda w, k: f"{k:>2}/{r['n']} {w[1]:.2f}-{w[2]:.2f}"
        print(f"  {r['class']:22} {f(r['owner'], r['k'][0]):>14} {f(r['agent'], r['k'][1]):>16} "
              f"{f(r['either'], r['k'][2]):>14}  {r['both_missed']:>4}")
    n = len(log)
    o = sum(d["owner"] for d in log); a = sum(d["agent"] for d in log); e = sum(d["owner"] or d["agent"] for d in log)
    print(f"  {'all classes':22} {o:>3}/{n} {wilson(o, n)[1]:.2f}-{wilson(o, n)[2]:.2f} "
          f"{a:>3}/{n} {wilson(a, n)[1]:.2f}-{wilson(a, n)[2]:.2f} {e:>3}/{n} {wilson(e, n)[1]:.2f}-{wilson(e, n)[2]:.2f}")
    mo = sum(v[0] for v in ASSUME.values()) / len(ASSUME); ma = sum(v[1] for v in ASSUME.values()) / len(ASSUME)
    print(f"  assumed rates behind the log: owner {mo:.2f}, reviewer agent {ma:.2f}")
    print()
    print("what correlated misses cost (mean 'either' rate over 200 synthetic drills of the same size):")
    for s in (0.0, 0.5, 0.9):
        rates = []
        for seed in range(200):
            lg = drill(seed=seed, shared=s)
            rates.append(sum(d["owner"] or d["agent"] for d in lg) / len(lg))
        print(f"  shared difficulty {s:.1f}: either catches {sum(rates) / len(rates):.1%}")
    print()
    print("drills needed per class for a 95% interval of +/- h around a rate near 50%:")
    print("  " + ", ".join(f"h={h:.2f}: {drills_for(h)}" for h in (0.20, 0.15, 0.10, 0.05)))
    with open(os.path.join(HERE, "drill_out.json"), "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
