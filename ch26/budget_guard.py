"""Listing 26.5: budgets that throw, in the loop and at the gateway (synthetic, seed 911).

Part 1: one night of kbg items under four per-item ceilings (GBP, tokens, minutes, attempts) and the poison flag.
Part 2: a month of the reviewer agent behind a kgate workload budget: alert at 80%, degrade to the mid tier at 90%,
refuse at 100% (the pull request waits for a person; nothing fails open).
"""
import random, statistics
from prices import call_cost

class BudgetExceeded(Exception):
    pass

class ItemBudget:
    def __init__(self, gbp=6.0, tokens=2_000_000, minutes=90, attempts=3):
        self.cap = dict(gbp=gbp, tokens=tokens, minutes=minutes, attempts=attempts)
        self.used = dict(gbp=0.0, tokens=0, minutes=0.0, attempts=0)
    def spend(self, **kw):                          # called after every metered call, before the result is used
        for k, v in kw.items():
            if self.used[k] + v > self.cap[k]:
                raise BudgetExceeded(f"{k}: {self.used[k] + v:,.2f} > cap {self.cap[k]:,}")
            self.used[k] += v

def night(seed=911, n=24):
    rnd = random.Random(seed); spent = []; out = []
    kinds = ["ok"] * (n - 2) + ["poison", "hang"]; rnd.shuffle(kinds)
    for i, kind in enumerate(kinds):
        b = ItemBudget(); status = "done"
        try:
            for attempt in range(1, 10):
                b.spend(attempts=1)
                calls = rnd.randint(10, 20) if kind != "poison" else 15
                for c in range(calls):
                    tin = rnd.randint(20_000, 45_000) if kind != "poison" else rnd.randint(40_000, 60_000)   # re-reads one huge file
                    b.spend(gbp=call_cost("mid", int(tin * 0.2), 700, int(tin * 0.8)), tokens=tin + 700,
                            minutes=(95.0 if kind == "hang" and c == 3 else rnd.uniform(0.1, 0.4)))   # a test run that never returns
                if kind == "ok" and rnd.random() < 0.8: break
        except BudgetExceeded as e:
            status = f"failed: {e}"
        spent.append(b.used["gbp"]); out.append((f"KES-{2400 + i}", kind, b.used, status))
    med = statistics.median(spent)
    print(f"night of {n} items; median item GBP {med:.2f}; poison flag at 3x median = GBP {3 * med:.2f}")
    for tid, kind, u, status in out:
        flag = "  POISON" if u["gbp"] > 3 * med else ""
        if kind != "ok" or flag or status != "done":
            print(f"  {tid} {kind:6} GBP {u['gbp']:5.2f} tokens {u['tokens']:>9,} min {u['minutes']:5.1f} attempts {u['attempts']}  {status}{flag}")
    print(f"  total GBP {sum(spent):.2f}; {sum(1 for o in out if o[3] == 'done')} done, {sum(1 for o in out if o[3] != 'done')} failed with the cause attached")

class WorkloadBudget:
    def __init__(self, name, monthly_gbp):
        self.name, self.cap, self.spent, self.events = name, monthly_gbp, 0.0, []
    def route(self, day, wanted, est):              # checked at the gateway before the call fires
        if self.spent + est > self.cap:
            return None
        frac = self.spent / self.cap
        if frac >= 0.9 and wanted == "large":
            return "mid"
        return wanted
    def record(self, day, cost):
        before = self.spent / self.cap; self.spent += cost; after = self.spent / self.cap
        for mark, what in ((0.8, "alert to owner (Tom)"), (0.9, "degrade large -> mid")):
            if before < mark <= after: self.events.append((day, what))

def reviewer_month(seed=911, cap=185.0):
    rnd = random.Random(seed); wb = WorkloadBudget("reviewer", cap); refused = degraded = reviewed = 0
    for day in range(1, 31):
        if day % 7 in (6, 0): continue                    # weekends
        prs = rnd.randint(26, 36) + (70 if day in (18, 19, 20) else 0)   # the refactor wave
        for _ in range(prs):
            tin = rnd.randint(50_000, 110_000); est = call_cost("large", tin * 0.7, 2_100, tin * 0.3)
            m = wb.route(day, "large", est)
            if m is None:
                refused += 1; continue
            degraded += m != "large"; reviewed += 1
            wb.record(day, call_cost(m, tin * 0.7, 2_100, tin * 0.3))
        if refused and not any(e[1].startswith("refuse") for e in wb.events): wb.events.append((day, "refuse: PRs wait for a person"))
    print(f"\nreviewer agent, monthly budget GBP {cap:.0f}: reviewed {reviewed}, on mid tier {degraded}, refused {refused}; spent GBP {wb.spent:.2f}")
    for d, e in wb.events: print(f"  day {d:2}: {e}")

if __name__ == "__main__":
    night(); reviewer_month()
