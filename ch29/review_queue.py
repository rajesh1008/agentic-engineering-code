"""Listing 29.2: an area's review capacity as a queue. The import path, April-August 2031.

Agent changes arrive at the import path through the working day (factory importer line and interactive sessions).
Each needs a review whose time follows the solo-importer profile of Listing 29.1 (three checkpoints of about eleven
minutes, so about half an hour a change). Each trusted reviewer has a daily budget of review minutes for this area
(the rest of their day is other work). A change goes to the on-duty reviewer with the least work waiting; the
primary takes it first when the primary's queue is no longer than anyone else's. Work not reached carries to the
next day. When the work waiting for a reviewer on a day exceeds their budget, each review is squeezed in proportion;
a review given under 60 per cent of what it needs counts as an approval without understanding (Listing 29.1's rule).
Synthetic, seeded; Kestrel Ledger is an illustrative case and every budget is an assumption. Standard library only.
"""
import math
import random

DAYS = 60                      # working days in a quarter
ARRIVALS_PER_DAY = 7.0         # agents' changes reaching import-path review per day (Q1 2031 count)
REVIEW_MIN = 33.0              # median minutes one change needs (3 checkpoints x ~11 min)
FLOOR = 0.5                    # a reviewer under pressure squeezes each review down to half, no further
SCENARIOS = {
    # name: ({reviewer: daily minutes for this area}, primaries in fortnightly turn, share of changes that ask for
    #        the primary by name, {reviewer: (first absent day, last absent day)})
    "Q1: two trusted (as audited)": ({"Tom": 150, "Anjali": 75}, ["Tom"], 0.6, {}),
    "Q1 + Tom away a fortnight": ({"Tom": 150, "Anjali": 75}, ["Tom"], 0.6, {"Tom": (20, 29)}),
    "rotation of four (from 14 Apr)": ({"Tom": 90, "Priyanka": 90, "Divya": 90, "Anjali": 60},
                                       ["Priyanka", "Divya", "Anjali", "Tom"], 0.3, {}),
    "rotation, nobody asks by name": ({"Tom": 90, "Priyanka": 90, "Divya": 90, "Anjali": 60},
                                      ["Priyanka", "Divya", "Anjali", "Tom"], 0.0, {}),
    "rotation + two away (Aug)": ({"Tom": 90, "Priyanka": 90, "Divya": 90, "Anjali": 60},
                                  ["Priyanka", "Divya", "Anjali", "Tom"], 0.3, {"Tom": (20, 29), "Priyanka": (22, 26)}),
}


def poisson(rng, lam):
    k, p, L = 0, 1.0, math.exp(-lam)
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def simulate(budgets, primaries, ask, away, rate=ARRIVALS_PER_DAY, seed=31):
    rng = random.Random(seed)
    queue = {r: [] for r in budgets}          # per reviewer: [arrival day, minutes needed]
    waits, fast, done, by = [], 0, 0, {r: 0 for r in budgets}
    for day in range(DAYS):
        on = [r for r in budgets if not (away.get(r, (-1, -2))[0] <= day <= away.get(r, (-1, -2))[1])]
        primary = primaries[(day // 10) % len(primaries)]
        for _ in range(poisson(rng, rate)):
            if primary in on and rng.random() < ask:
                r = primary
            else:
                r = min(on, key=lambda x: (sum(m for _, m in queue[x]) / budgets[x], x))
            queue[r].append([day, rng.lognormvariate(math.log(REVIEW_MIN), 0.45)])
        for r in on:
            need = sum(m for _, m in queue[r])
            squeeze = 1.0 if need <= budgets[r] else max(budgets[r] / need, FLOOR)
            budget = budgets[r]
            while queue[r]:
                d, m = queue[r][0]
                if m * squeeze > budget + 1e-9:
                    break                                    # carried to tomorrow
                budget -= m * squeeze
                queue[r].pop(0)
                waits.append(day - d)
                fast += squeeze < 0.6
                done += 1
                by[r] += 1
    waits.sort()
    return dict(done=done, left=sum(len(q) for q in queue.values()), p50=waits[len(waits) // 2],
                p90=waits[int(0.9 * len(waits))], late=sum(w > 0 for w in waits) / len(waits), fast=fast / done, top=max(by, key=by.get),
                top_share=max(by.values()) / done, by=by)


if __name__ == "__main__":
    print(f"import path: {ARRIVALS_PER_DAY:.0f} agent changes/day, ~{REVIEW_MIN:.0f} min review each, {DAYS} working days\n")
    print(f"{'scenario':32} {'reviewed':>8} {'left':>5} {'next day+':>9} {'p90':>5} {'squeezed':>8}  busiest reviewer")
    for name, (b, prim, ask, away) in SCENARIOS.items():
        r = simulate(b, prim, ask, away)
        print(f"{name:32} {r['done']:8} {r['left']:5} {r['late']:9.1%} {r['p90']:3} d {r['fast']:8.1%}  "
              f"{r['top']} {r['top_share']:.0%}")
    b, prim, ask, _ = SCENARIOS["rotation of four (from 14 Apr)"]
    print(f"\ncapacity: Q1 {sum(SCENARIOS['Q1: two trusted (as audited)'][0].values())} review-min/day, "
          f"rotation {sum(b.values())}; demand at 7/day about {ARRIVALS_PER_DAY * REVIEW_MIN * 1.1:.0f} (lognormal mean)")
    print("rotation as the import path grows:")
    for rate in (7, 8, 9, 10):
        r = simulate(b, prim, ask, {}, rate=rate)
        print(f"  {rate:2} changes/day: next day or later {r['late']:.1%}, wait p90 {r['p90']} d, squeezed {r['fast']:.1%}, left waiting at quarter end {r['left']}")
