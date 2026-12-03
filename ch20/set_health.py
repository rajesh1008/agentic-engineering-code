"""Listing 20.7: a health check for an eval's task set. The importer eval at the end of April 2029 (83 tickets,
synthetic, shaped like the Kestrel case): which tickets still carry information, which are stale, which have leaked
into the skill the eval is meant to test, and which kinds of statement production sees that the set does not.
Illustrative; seeded. Standard library only."""
import random
from collections import Counter

FEATURES = ["dd/mm/yyyy", "yyyy-mm-dd", "yyyymmdd", "mm/dd/yyyy", "dd.mm.yy", "drcr", "parens", "comma decimal",
            "page breaks", "footer", "multi-currency"]
PRODUCTION_MIX = {"dd/mm/yyyy": .41, "yyyy-mm-dd": .12, "yyyymmdd": .06, "mm/dd/yyyy": .04, "dd.mm.yy": .05,
                  "drcr": .27, "parens": .08, "comma decimal": .07, "page breaks": .18, "footer": .22,
                  "multi-currency": .09}


def task_set(seed=430):
    rnd = random.Random(seed)
    ts = []
    for i in range(83):
        f = {rnd.choices(FEATURES[:5], [.55, .15, .05, .03, .22])[0]}
        for x, p in (("drcr", .3), ("parens", .1), ("comma decimal", .05), ("page breaks", .1), ("footer", .25)):
            if rnd.random() < p:
                f.add(x)
        # last 30 CI runs, k = 5 each: successes per run for the current pair
        rate = rnd.choice([1.0] * 5 + [0.95, 0.9, 0.8, 0.7, 0.6, 0.5, 0.3] + [0.0] * 0) if i not in (12, 57) else 0.0
        runs = [sum(rnd.random() < rate for _ in range(5)) for _ in range(30)]
        ts.append(dict(id=f"KES-{1350 + i}" if i < 48 else f"KES-{1700 + i}", feats=f, runs=runs,
                       bank=f"bank{rnd.randrange(31)}", added=2028 if i < 48 else 2029,
                       format_changed=i in (7, 33, 66), in_skill_examples=i in (3, 9, 18, 24, 40, 51)))
    return ts


def health(ts):
    out = {}
    out["saturated"] = [t["id"] for t in ts if all(r == 5 for r in t["runs"])]
    out["never pass"] = [t["id"] for t in ts if all(r == 0 for r in t["runs"])]
    out["stale (bank changed format)"] = [t["id"] for t in ts if t["format_changed"]]
    out["leaked into skill examples"] = [t["id"] for t in ts if t["in_skill_examples"]]
    cover = Counter(x for t in ts for x in t["feats"])
    gaps = {f: (cover[f] / len(ts), PRODUCTION_MIX[f]) for f in FEATURES if cover[f] / len(ts) < 0.5 * PRODUCTION_MIX[f]}
    return out, gaps


def main():
    ts = task_set()
    out, gaps = health(ts)
    print(f"importer eval, 30 April 2029 (synthetic): {len(ts)} tickets, last 30 CI runs, k = 5\n")
    for k, ids in out.items():
        shown = ", ".join(ids[:6]) + (" ..." if len(ids) > 6 else "")
        print(f"{k:28}{len(ids):>3}  {shown}")
    informative = [t for t in ts if t["id"] not in set(sum(out.values(), []))]
    print(f"\ntickets that can still move: {len(informative)} of {len(ts)}")
    print("\nfeatures production sees that the set under-samples (share in set vs share of statements)")
    for f, (a, b) in gaps.items():
        print(f"  {f:16}{a:5.0%} vs {b:4.0%}")
    if not gaps:
        print("  none")


if __name__ == "__main__":
    main()
