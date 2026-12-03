"""Cost of delay for a review queue: what waiting costs, and which order of work costs least.

Part 1 reproduces Joshua Arnold's CD3 example (Black Swan Farming) as a check on the method.
Part 2 prices an illustrative Kestrel review queue (end of July 2026) under three orders.
Part 3 uses Little's law to turn a review wait into a weekly delay cost.
All Kestrel numbers are illustrative inputs, not measurements. Stdlib only.
Run:  python3 cost_of_delay.py
"""
import random

ENG_PER_DAY = 1.20 * 60 * 8      # loaded engineer cost per working day (same rate as unit_cost.py)


def delay_cost(jobs, capacity=1.0):
    """jobs: list of (name, cost_of_delay_per_unit_time, duration). Done one after another.
    Returns total delay cost and per-job finish times. Each job accrues its cost of
    delay until it finishes (Arnold's convention)."""
    t, total, finish = 0.0, 0.0, {}
    for name, cod, dur in jobs:
        t += dur / capacity
        total += cod * t
        finish[name] = t
    return total, finish


def cd3(job):
    return job[1] / job[2]


ORDERS = {
    "first in, first out": lambda jobs: list(jobs),
    "shortest first":      lambda jobs: sorted(jobs, key=lambda j: j[2]),
    "CD3 (CoD / duration)": lambda jobs: sorted(jobs, key=cd3, reverse=True),
}

# Part 1: Arnold's three features (cost of delay per week, duration in weeks)
ARNOLD = [("A", 1000, 5), ("B", 4000, 1), ("C", 5000, 2)]

# Part 2: illustrative queue, end of July 2026.
# class: (count, cost of delay per working day, senior review hours per change)
QUEUE = {
    "money-path fix":        (9, 400, 1.5),
    "importer (onboarding)": (6, 250, 1.0),
    "renewal feature":       (8, 120, 1.2),
    "application change":    (18, 30, 0.7),
    "refactor or tidy":      (12, 5, 0.8),
    "docs and config":       (10, 2, 0.2),
}
REVIEW_HOURS_PER_DAY = 6.0      # two senior reviewers, about three hours of review each a day


def kestrel_jobs(seed=7):
    jobs = []
    for cls, (n, cod, hrs) in QUEUE.items():
        jobs += [(f"{cls} #{i + 1}", cod, hrs) for i in range(n)]
    random.Random(seed).shuffle(jobs)      # arrival order mixes the classes
    return jobs


def part1():
    print("Part 1: Arnold's CD3 example (cost per week, weeks)")
    base = None
    for label, order in ORDERS.items():
        jobs = order(ARNOLD)
        total, _ = delay_cost(jobs)
        base = base or total
        seq = "".join(j[0] for j in jobs)
        print(f"  {label:<22} order {seq}  delay cost {total:>8,.0f}"
              f"  ({(total - base) / base:+.0%} vs FIFO)")


def part2():
    jobs = kestrel_jobs()
    hours = sum(j[2] for j in jobs)
    per_day = sum(j[1] for j in jobs)
    print(f"\nPart 2: Kestrel review queue, {len(jobs)} changes, {hours:.1f} review hours,"
          f" {REVIEW_HOURS_PER_DAY:.0f} review hours a day")
    print(f"  the queue accrues {per_day:,.0f} a working day while it waits"
          f" ({per_day / ENG_PER_DAY:.1f} engineer-days a day)")
    print(f"  {'order':<22}{'delay cost':>11}{'money-path last done (d)':>26}{'last change done (d)':>22}")
    results = {}
    for label, order in ORDERS.items():
        total, fin = delay_cost(order(jobs), REVIEW_HOURS_PER_DAY)
        money = max(v for k, v in fin.items() if k.startswith("money"))
        results[label] = total
        print(f"  {label:<22}{total:>11,.0f}{money:>26.1f}{max(fin.values()):>22.1f}")
    best = results["CD3 (CoD / duration)"]
    print(f"  CD3 saves {results['first in, first out'] - best:,.0f} against FIFO on this queue alone")


def part3(arrivals_per_week=8, cod=400):
    print("\nPart 3: Little's law, money-path changes"
          f" ({arrivals_per_week}/week, cost of delay {cod}/day)")
    for month, wait in (("July", 2.9), ("October", 0.4)):
        waiting = arrivals_per_week / 5 * wait          # L = lambda * W, per working day
        weekly = waiting * cod * 5
        print(f"  {month:<8} wait {wait:.1f} d  -> {waiting:4.1f} waiting on average,"
              f" delay cost {weekly:>6,.0f} a week")
    saved = arrivals_per_week * cod * (2.9 - 0.4)
    print(f"  difference {saved:,.0f} a week; one engineer costs {ENG_PER_DAY * 5:,.0f} a week")


if __name__ == "__main__":
    part1()
    part2()
    part3()
