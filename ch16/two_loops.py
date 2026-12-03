"""Two loops, one review team (Chapter 16): the dependency loop and the March 2028 docs loop.

Each night the dependency loop opens a batch PR if fewer than two of its PRs are open (two
approvals each), a major upgrade now and then, and a security fix on two nights (fast path).
The docs loop regenerates API reference pages: as first written it opens one PR per module
whose docstrings changed that day; a newer PR for a module makes the older one stale.
Reviewers have four approvals a day for loop PRs between them; within a day they
take the quick one-approval PRs first. Three policies are compared over 30
working days. Every number is an assumption of the lab, seeded.  Run: python3 two_loops.py
"""
import random, statistics

DAYS, SLOTS, SECURITY_DAYS = 30, 4, (9, 22)   # four approvals a day left for loop PRs


def simulate(policy, seed=328):
    rng = random.Random(seed)
    prs, merged, wasted, pid = [], [], 0, 0
    docs_merged_day, stale_days = 0, []
    for day in range(1, DAYS + 1):
        # night: both loops run
        deps_open = [p for p in prs if p["loop"] == "deps" and not p["security"]]
        if len(deps_open) < 2:                                       # backpressure: at most two open
            pid += 1; prs.append(dict(id=pid, loop="deps", need=2, opened=day, security=False, module=None))
        if len(deps_open) == 0 and day % 4 == 0:                     # a major upgrade, alone, now and then
            pid += 1; prs.append(dict(id=pid, loop="deps", need=2, opened=day, security=False, module=None))
        if day in SECURITY_DAYS:
            pid += 1; prs.append(dict(id=pid, loop="deps", need=2, opened=day, security=True, module=None))
        changed = rng.sample(["api", "matching", "posting", "importers", "reports", "auth"], rng.randint(1, 5))
        if policy["docs_supersede"]:
            prs[:] = [p for p in prs if p["loop"] != "docs"]          # the one docs PR is regenerated in place
            pid += 1; prs.append(dict(id=pid, loop="docs", need=1, opened=day, security=False, module="all"))
        else:
            for m in changed:
                for p in prs:
                    if p["loop"] == "docs" and p["module"] == m: p["stale"] = True
                pid += 1; prs.append(dict(id=pid, loop="docs", need=1, opened=day, security=False, module=m))
        # day: reviewers
        slots, used = SLOTS, {"deps": 0, "docs": 0}
        order = sorted(prs, key=lambda p: (not p["security"], p["opened"], p["need"], p["id"]))
        for p in order:
            if slots == 0: break
            budget = policy["budget"].get(p["loop"])
            if budget is not None and not p["security"] and used[p["loop"]] >= budget: continue
            take = min(p["need"], slots)
            if budget is not None and not p["security"]: take = min(take, budget - used[p["loop"]])
            if take <= 0: continue
            p["need"] -= take; slots -= take; used[p["loop"]] += take
            if p["need"] == 0:
                prs.remove(p)
                if p.get("stale"): wasted += 1
                else:
                    merged.append(dict(p, merged=day))
                    if p["loop"] == "docs": docs_merged_day = day
        stale_days.append(day - docs_merged_day)
    deps = [m for m in merged if m["loop"] == "deps" and not m["security"]]
    sec = [m["merged"] - m["opened"] for m in merged if m["security"]]
    return {
        "deps PRs merged": len(deps),
        "deps median days to merge": statistics.median(m["merged"] - m["opened"] for m in deps) if deps else None,
        "security fix days to merge": sec,
        "docs PRs merged": sum(1 for m in merged if m["loop"] == "docs"),
        "approvals on stale docs PRs": wasted,
        "docs PRs open at end": sum(1 for p in prs if p["loop"] == "docs"),
        "max days docs behind main": max(stale_days),
    }


POLICIES = {
    "shared queue, oldest first": dict(budget={}, docs_supersede=False),
    "per-loop budgets (deps 3, docs 1)": dict(budget={"deps": 3, "docs": 1}, docs_supersede=False),
    "budgets + one docs PR, updated": dict(budget={"deps": 3, "docs": 1}, docs_supersede=True),
}

if __name__ == "__main__":
    print(f"{DAYS} working days, {SLOTS} approvals a day, security fixes on days {SECURITY_DAYS}")
    for name, pol in POLICIES.items():
        r = simulate(pol)
        print(f"\n{name}")
        for k, v in r.items():
            print(f"  {k:<30} {v}")
