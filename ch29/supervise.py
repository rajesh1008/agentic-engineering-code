"""Listing 29.1: the orchestration tax. A supervision-load model for one person running N agents in parallel.

Each agent works on its own for a while, then raises a checkpoint (a plan, a question, a pull request) and waits.
One person serves the checkpoints in arrival order. Three costs grow with N: a context switch before each review
that gets longer the more threads the person is holding, rework when two agents' changes collide (more pairs, more
collisions), and review pressure: when checkpoints queue up, the person spends less than the review needs. A review
that gets under 60 per cent of the time it needs is counted as an approval without understanding.
Synthetic, seeded; Kestrel Ledger is an illustrative case. Standard library only.
"""
import heapq
import math
import random

DAY_MIN = 7 * 60          # supervised minutes in a working day
PROFILES = {
    # work (mean minutes an agent runs alone), review (median minutes a checkpoint needs), collide (per pair, per merge),
    # checkpoints per change
    "importer features (solo)":  dict(work=38, review=11, collide=0.05, per_change=3),
    "deps and docs (autopilot)": dict(work=55, review=3.5, collide=0.01, per_change=1),
}


def simulate(n_agents, profile, days=40, seed=29):
    p = PROFILES[profile]
    rng = random.Random(seed * 100 + n_agents)
    out = dict(changes=0, reviews=0, unread=0, idle=0.0, busy=0.0, rework=0)
    for _ in range(days):
        events = [(rng.expovariate(1 / p["work"]), a) for a in range(n_agents)]
        heapq.heapify(events)
        free_at, queue_since, progress = 0.0, {}, [0] * n_agents
        while events:
            t, a = heapq.heappop(events)
            if t >= DAY_MIN:
                continue
            start = max(t, free_at)
            waiting = sum(1 for (tt, _) in events if tt <= start) + 1    # checkpoints already raised
            switch = 1.5 + 0.75 * (n_agents - 1)                          # holding more threads costs more to re-load
            need = rng.lognormvariate(math.log(p["review"]), 0.5)
            pressure = max(0.35, 1 - 0.22 * (waiting - 1))               # a queue squeezes each review
            spent = need * pressure
            out["reviews"] += 1
            if spent < 0.6 * need:
                out["unread"] += 1
            end = start + switch + spent
            out["busy"] += switch + spent
            out["idle"] += start - t
            free_at = end
            progress[a] += 1
            if progress[a] >= p["per_change"]:
                progress[a] = 0
                pairs = n_agents - 1
                if rng.random() < 1 - (1 - p["collide"]) ** pairs:       # collides with another agent's change
                    out["rework"] += 1
                    progress[a] = p["per_change"] - 1                   # one more round before it can merge
                else:
                    out["changes"] += 1
            heapq.heappush(events, (end + rng.expovariate(1 / p["work"]), a))
    d = days
    return dict(n=n_agents, changes=out["changes"] / d, unread=out["unread"] / max(1, out["reviews"]),
                util=out["busy"] / (DAY_MIN * d), idle=out["idle"] / (n_agents * DAY_MIN * d), rework=out["rework"] / d)


def limit(rows, max_unread=0.05, min_gain=0.5):
    """The largest N whose unread rate stays under the bar and whose extra agent still adds min_gain changes a day."""
    best = 1
    for prev, row in zip(rows, rows[1:]):
        if row["unread"] <= max_unread and row["changes"] - prev["changes"] >= min_gain:
            best = row["n"]
        else:
            break
    return best


def divya_trail(seed=2031):
    """Synthetic approval events from the audit trail: (day, agents in flight that day, minutes the review took)."""
    rng = random.Random(seed)
    rows = []
    for day in range(60):
        k = rng.choice([1, 2, 2, 3, 3, 3, 4, 4, 5])
        for _ in range(int(2.2 * k)):
            need = rng.lognormvariate(math.log(11), 0.5)
            squeeze = max(0.3, 1 - 0.23 * max(0, k - 3) - rng.random() * 0.1)
            rows.append((day, k, need * squeeze))
    return rows


def from_trail(rows):
    """Group approvals by how many agents the approver had in flight that day: the measurement anyone can repeat."""
    out = []
    for k in sorted({r[1] for r in rows}):
        mins = sorted(r[2] for r in rows if r[1] == k)
        out.append((k, len({r[0] for r in rows if r[1] == k}), len(mins),
                    sum(m < 4 for m in mins) / len(mins), mins[len(mins) // 2]))
    return out


if __name__ == "__main__":
    for prof in PROFILES:
        rows = [simulate(n, prof) for n in range(1, 8)]
        print(f"{prof}")
        print("  agents  merged/day  day used*  agents waiting  rework/day  approvals without understanding")
        for r in rows:
            print(f"  {r['n']:>6}  {r['changes']:>10.1f}  {r['util']:>10.0%}  {r['idle']:>14.0%}  {r['rework']:>10.1f}  {r['unread']:>14.1%}")
        print(f"  limit (unread <= 5%, next agent adds >= 0.5 merged/day): {limit(rows)}\n")
    print("* share of a 7-hour supervised day spent switching and reviewing; over 100% means reviews ran past the day\n")
    print("Divya's trail, 12 weeks to Fri 28 Mar 2031 (synthetic): approvals by agents in flight that day")
    print("  in flight  days  approvals  under 4 min  median review")
    for k, days, n, fast, med in from_trail(divya_trail()):
        print(f"  {k:>9}  {days:>4}  {n:>9}  {fast:>11.0%}  {med:>9.1f} min")
