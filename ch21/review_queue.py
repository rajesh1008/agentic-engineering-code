"""Listing 21.4: score diffs for review risk, rank the queue, and see what a fixed review budget catches.

    python3 review_queue.py

The scorer is the deliverable: a transparent sum of named terms a reviewer can argue with.
The queue is SYNTHETIC (seed 21): 20 working days of agent pull requests whose features and latent
defects come from the assumptions in ASSUME. The simulation compares orderings under one budget;
the second run replaces the defect model with pure chance to show what ranking cannot do.
"""
import math, random

ASSUME = {
    "prs_per_day": 24, "days": 20, "budget_min_per_day": 150,     # Tom and Divya's focused review time, 75 min each
    "minutes": lambda pr: min(6 + 0.06 * (pr["added"] + pr["deleted"]), 50),
    "catch_if_reviewed": 0.7, "catch_skimmed": 0.25,          # skimmed = merged on gates + a glance
    "base_defect": 0.03,
}

KINDS = [("feature", 0.30), ("fix", 0.25), ("refactor", 0.12), ("deps", 0.15), ("docs", 0.10), ("tests", 0.08)]


def score(pr):
    """Review-risk score. Each term is a reason a person can read on the queue."""
    terms = {
        "money path": 3.0 if pr["money"] else 0.0,
        "deletes on money path": 2.0 if pr["money"] and pr["deleted"] > 5 else 0.0,
        "replaces a function": 2.0 if pr["consolidation"] else 0.0,
        "shared surface": 1.5 if pr["shared"] else 0.0,
        "size": round(math.log2(1 + pr["added"] + pr["deleted"]) / 2, 2),
        "no test change": 1.5 if pr["test_delta"] == 0 and pr["kind"] not in ("docs", "tests") else 0.0,
        "unneeded hunks": round(3.0 * pr["unneeded"], 2),
        "claims check failed": 3.0 if pr["claims_failed"] else 0.0,
    }
    return round(sum(terms.values()), 2), {k: v for k, v in terms.items() if v}


def latent_defect(pr, rng, null=False):
    if null:
        return rng.random() < 0.08
    z = math.log(ASSUME["base_defect"] / (1 - ASSUME["base_defect"]))
    z += 1.2 * pr["money"] + 1.0 * pr["consolidation"] + 0.8 * pr["shared"] + 0.25 * math.log2(1 + pr["added"] + pr["deleted"]) / 2
    z += 0.9 * (pr["test_delta"] == 0) + 1.5 * pr["unneeded"] + 1.1 * pr["claims_failed"]
    return rng.random() < 1 / (1 + math.exp(-z))


def make_queue(seed=21, null=False):
    rng = random.Random(seed)
    prs = []
    for day in range(ASSUME["days"]):
        for k in range(ASSUME["prs_per_day"]):
            kind = rng.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
            size = int(rng.lognormvariate(3.6, 0.9))
            pr = {"id": f"#{2200 + len(prs)}", "day": day, "seq": k, "kind": kind,
                  "added": size if kind != "refactor" else size // 3, "deleted": int(size * rng.uniform(0.1, 0.6)),
                  "money": rng.random() < (0.25 if kind in ("feature", "fix", "refactor") else 0.03),
                  "shared": rng.random() < 0.12, "consolidation": kind == "refactor" and rng.random() < 0.5,
                  "test_delta": 0 if rng.random() < (0.5 if kind in ("refactor", "deps") else 0.2) else rng.randint(5, 80),
                  "unneeded": round(rng.betavariate(1.2, 8), 2), "claims_failed": rng.random() < 0.10}
            if kind == "refactor":
                pr["deleted"] = max(pr["deleted"], pr["added"] + 5)
            pr["defect"] = latent_defect(pr, rng, null)
            prs.append(pr)
    return prs


def simulate(prs, order, seed=7):
    caught = escaped = money_escaped = reviewed = 0
    by_day = {}
    for pr in prs:
        by_day.setdefault(pr["day"], []).append(pr)
    for day, todays in sorted(by_day.items()):
        budget = ASSUME["budget_min_per_day"]
        for pr in order(todays):
            need = ASSUME["minutes"](pr)
            full = budget >= need
            budget -= need if full else 0
            reviewed += full
            p = ASSUME["catch_if_reviewed"] if full else ASSUME["catch_skimmed"]
            hit = random.Random(f"{seed}-{pr['id']}").random() < p   # same draw per PR in every ordering
            if pr["defect"]:
                if hit:
                    caught += 1
                else:
                    escaped += 1
                    money_escaped += pr["money"]
    return reviewed, caught, escaped, money_escaped


ORDERS = {
    "first in, first out": lambda q: sorted(q, key=lambda p: p["seq"]),
    "smallest first": lambda q: sorted(q, key=lambda p: p["added"] + p["deleted"]),
    "risk score": lambda q: sorted(q, key=lambda p: -score(p)[0]),
    "risk per minute": lambda q: sorted(q, key=lambda p: -score(p)[0] / ASSUME["minutes"](p)),
}


def main():
    prs = make_queue()
    day0 = [p for p in prs if p["day"] == 0]
    tidy = {"id": "#2291", "day": 0, "seq": 99, "kind": "refactor", "added": 31, "deleted": 84, "money": True,
            "shared": False, "consolidation": True, "test_delta": 0, "unneeded": 0.0, "claims_failed": True, "defect": True}
    ranked = sorted(day0 + [tidy], key=lambda p: -score(p)[0])
    print(f"day 1 queue: {len(ranked)} pull requests, top 6 by review-risk score")
    for pr in ranked[:6]:
        s, terms = score(pr)
        print(f"  {pr['id']:6} {pr['kind']:9} +{pr['added']:<4} -{pr['deleted']:<4} {s:5.2f}  " +
              ", ".join(f"{k} {v:g}" for k, v in terms.items()))
    print(f"  #2291 ranks {[p['id'] for p in ranked].index('#2291') + 1} of {len(ranked)}; its first in, first out "
          f"position was {len(day0) + 1} of {len(ranked)}")
    for label, null in (("assumed defect model", False), ("defects by pure chance (null)", True)):
        q = make_queue(null=null)
        d = sum(p["defect"] for p in q)
        dm = sum(p["defect"] and p["money"] for p in q)
        print(f"\n{label}: {len(q)} PRs over {ASSUME['days']} days, {d} with a latent defect ({dm} on the money path); "
              f"budget {ASSUME['budget_min_per_day']} min/day")
        print(f"  {'order':22} {'reviewed in full':>17} {'caught':>7} {'escaped':>8} {'money-path escapes':>19}")
        for name, order in ORDERS.items():
            r, c, e, m = simulate(q, order)
            print(f"  {name:22} {r:17} {c:7} {e:8} {m:19}")


if __name__ == "__main__":
    main()
