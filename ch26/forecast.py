"""Forecasting the model bill from units of work, and pricing a committed-spend offer (Listing 26.7).
Volumes, unit costs, plans and the offer are ILLUSTRATIVE (Kestrel, November 2030).
usage: python3 forecast.py"""
import random, statistics

MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov"]
INVOICE = [9601, 9180, 8020, 6940, 6420]                 # GBP; the trend a spreadsheet would extend
UNIT_GBP = {"dispute": 0.15, "pr_review": 0.21, "session": 3.10, "format": 9.80, "kbg_item": 0.96, "ticket": 0.06}
NOV_UNITS = {"dispute": 3100, "pr_review": 520, "session": 1250, "format": 3, "kbg_item": 900, "ticket": 1800}
OTHER_GBP = 970                                          # deps, docs, shadow explainer, residual
PLAN = {"dispute": 0.06, "pr_review": 0.02, "session": 0.00, "format": 0.0, "kbg_item": 0.04, "ticket": 0.05}  # growth/month

def trend(months_ahead):
    n = len(INVOICE); xs = range(n)
    mx, my = statistics.mean(xs), statistics.mean(INVOICE)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, INVOICE)) / sum((x - mx) ** 2 for x in xs)
    return [my + b * (n - 1 + k - mx) for k in range(1, months_ahead + 1)]

def by_units(months_ahead, plan=PLAN, unit=UNIT_GBP, other=OTHER_GBP):
    out = []
    for k in range(1, months_ahead + 1):
        out.append(other + sum(NOV_UNITS[u] * (1 + plan[u]) ** k * unit[u] for u in unit))
    return out

def commit_outcomes(commit_gbp=6000, discount=0.20, months=12, runs=10_000, seed=1130):
    """Each run draws growth noise, a 30% chance of a vendor price cut of 25% in a random month, and a 15% chance
    Kestrel moves the large tier to another vendor in a random month. Commit = pay max(commit, discounted usage)."""
    rnd = random.Random(seed); saving = []
    for _ in range(runs):
        cut_at = rnd.randrange(months) if rnd.random() < 0.30 else None
        move_at = rnd.randrange(months) if rnd.random() < 0.15 else None
        plan = {u: g + rnd.gauss(0, 0.02) for u, g in PLAN.items()}
        spend = by_units(months, plan)
        pay_list = pay_commit = 0.0
        for m, s in enumerate(spend):
            s *= 0.75 if cut_at is not None and m >= cut_at else 1.0
            on_vendor = s * (0.4 if move_at is not None and m >= move_at else 1.0)   # 60% of spend leaves with the large tier
            pay_list += s
            pay_commit += max(commit_gbp, on_vendor * (1 - discount)) + (s - on_vendor)
        saving.append(pay_list - pay_commit)
    saving.sort()
    return statistics.mean(saving), sum(x < 0 for x in saving) / runs, saving[runs // 20], saving[-runs // 20]

if __name__ == "__main__":
    t, u = trend(4), by_units(4)
    print("month    trend of invoices   units x unit cost")
    for m, a, b in zip(["Dec", "Jan", "Feb", "Mar"], t, u):
        print(f"  {m}      {a:9,.0f}          {b:9,.0f}")
    print(f"Nov check: units x unit cost + other = {OTHER_GBP + sum(NOV_UNITS[k] * UNIT_GBP[k] for k in UNIT_GBP):,.0f} (invoice 6,420)")
    for commit, disc in ((6000, 0.20), (5000, 0.15), (7000, 0.25)):
        mean, p_loss, p5, p95 = commit_outcomes(commit, disc)
        print(f"commit GBP {commit:,}/month for 12 months at {disc:.0%} off: mean saving {mean:7,.0f}  "
              f"P(loses money) {p_loss:5.1%}  5th-95th pct {p5:7,.0f} to {p95:7,.0f}")
