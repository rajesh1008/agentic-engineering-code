"""Listing 27.8: who approves what. One synthetic month (20 working days, November 2030) of decisions Kestrel's
unattended agents asked people for, routed two ways:
  ALL-SYNC   every medium- or high-risk action interrupts an approver now
  GRADUATED  low runs; medium joins a queue read at 11:00 and 16:00; high interrupts now, 30-minute timeout,
             and a timeout does nothing (the action waits, a backup approver is told)
Then the feedback loop: rejection rates by category say which tier each category belongs in.
Illustrative; seeded. Standard library only."""
import random, statistics

# category: (tier, per working day, chance an approver rejects or edits it)
CATEGORIES = {
    "deps: version bump, existing package": ("low", 3.1, 0.00),
    "deps: new top-level package (any PR)": ("high", 0.3, 0.35),
    "cleanup: delete merged branch": ("low", 0.7, 0.00),
    "cleanup: delete unmerged branch": ("medium", 0.4, 0.10),
    "kbg: change under matching/ or posting/": ("high", 1.2, 0.22),
    "kbg: change elsewhere": ("medium", 6.5, 0.06),
    "docs: generated page": ("medium", 2.0, 0.0),
    "onboarding: message to a customer": ("medium", 1.1, 0.12),
    "onboarding: new parser for a live feed": ("high", 0.5, 0.30),
    "egress: new host requested": ("high", 0.4, 0.45),
    "reviewer: rule change proposal": ("medium", 0.9, 0.31),
}
APPROVERS = ["Anjali", "Rahul", "Tom"]
DAY_MIN = 8 * 60          # 09:00-17:00
BATCHES = (2 * 60, 7 * 60)  # 11:00 and 16:00
FATIGUE = 8               # interrupts in one working day for one person


def month(seed=1130):
    rnd = random.Random(seed)
    ev = []
    for day in range(20):
        for cat, (tier, rate, rej) in CATEGORIES.items():
            n = max(0, round(rnd.gauss(rate, rate ** 0.5))) if rate >= 1 else int(rnd.random() < rate)
            for _ in range(n):
                ev.append(dict(day=day, t=rnd.randint(0, DAY_MIN - 1), cat=cat, tier=tier,
                               rejected=rnd.random() < rej, who=rnd.choice(APPROVERS),
                               answer_after=rnd.expovariate(1 / 18)))   # minutes a person takes to look, when interrupted
    return ev


def simulate(ev, policy):
    interrupts, waits_sync, waits_async, timeouts = [], [], [], 0
    per_day = {}
    for e in ev:
        sync = e["tier"] in ("medium", "high") if policy == "ALL-SYNC" else e["tier"] == "high"
        if e["tier"] == "low":
            continue
        if sync:
            interrupts.append(e)
            k = (e["day"], e["who"])
            per_day[k] = per_day.get(k, 0) + 1
            if e["answer_after"] > 30:
                timeouts += 1
            waits_sync.append(min(e["answer_after"], 30))
        else:
            nxt = next((b for b in BATCHES if b >= e["t"]), BATCHES[0] + DAY_MIN + 16 * 60)
            waits_async.append(nxt - e["t"])
    tired = sum(1 for v in per_day.values() if v >= FATIGUE)   # person-days with FATIGUE or more interrupts
    return dict(interrupts=len(interrupts), per_day=len(interrupts) / 20, peak=max(per_day.values()),
                tired_hours=tired, sync_wait=statistics.median(waits_sync) if waits_sync else 0,
                async_wait=statistics.median(waits_async) if waits_async else 0, timeouts=timeouts,
                queued=len(waits_async))


def feedback(ev):
    rows = []
    for cat, (tier, _, _) in CATEGORIES.items():
        xs = [e for e in ev if e["cat"] == cat]
        if tier == "low" or not xs:
            continue
        r = sum(e["rejected"] for e in xs)
        rate = r / len(xs)
        if rate == 0 and len(xs) >= 30:
            note = "no rejections in 30+: candidate to lower the tier"
        elif rate >= 0.2:
            note = "rejected often: fix the agent's spec before adding approvers"
        else:
            note = "keep"
        rows.append((cat, tier, len(xs), r, rate, note))
    return rows


def main():
    ev = month()
    by = {t: sum(e["tier"] == t for e in ev) for t in ("low", "medium", "high")}
    print(f"November 2030 (synthetic): {len(ev)} decisions; low {by['low']}, medium {by['medium']}, high {by['high']}\n")
    print(f"{'policy':10}{'interrupts':>11}{'/day':>6}{'peak':>6}{'days>=8':>9}{'sync wait':>10}{'timeouts':>9}{'queue wait':>11}")
    for p in ("ALL-SYNC", "GRADUATED"):
        s = simulate(ev, p)
        qw = f"{s['async_wait'] / 60:.1f} h" if s["queued"] else "-"
        print(f"{p:10}{s['interrupts']:>11}{s['per_day']:>6.1f}{s['peak']:>6}{s['tired_hours']:>9}"
              f"{s['sync_wait']:>8.0f} m{s['timeouts']:>9}{qw:>11}")
    print("\nfeedback from approvers' decisions")
    for cat, tier, n, r, rate, note in feedback(ev):
        print(f"  {cat:42}{tier:7}{n:>4}{r:>4}  {100 * rate:4.0f}%  {note}")


if __name__ == "__main__":
    main()
