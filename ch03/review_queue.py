"""Review as the ceiling: a discrete-event simulation of a change pipeline.

Changes arrive (written by people or agents), wait for a human reviewer,
are reviewed, and either merge or go back for rework. Standard library only.
Run:  python3 review_queue.py
"""
import heapq, random, statistics

DAY = 8 * 60          # one working day, in minutes
DAYS = 60             # simulated working days

def simulate(name, arrivals_per_day, reviewers, review_min, rework_p,
             gate_reject_p=0.0, wip_limit=None, seed=7):
    rng = random.Random(seed)
    t_end = DAYS * DAY
    events = []                      # (time, seq, kind, change_id)
    seq = 0
    def push(t, kind, cid):
        nonlocal seq; seq += 1; heapq.heappush(events, (t, seq, kind, cid))
    # Poisson arrivals
    t, cid = 0.0, 0
    while True:
        t += rng.expovariate(arrivals_per_day / DAY)
        if t > t_end: break
        push(t, "arrive", cid); cid += 1
    created = {}; queue = []; free = reviewers
    merged_lead = []; area = 0.0; last_t = 0.0; in_system = 0
    gated = deferred = reviews = 0
    backlog = []                     # changes held back by the WIP limit
    def start_reviews(now):
        nonlocal free, reviews
        while free and queue:
            c = queue.pop(0); free -= 1; reviews += 1
            push(now + rng.expovariate(1 / review_min), "reviewed", c)
    while events:
        now, _, kind, c = heapq.heappop(events)
        if now > t_end: break
        area += in_system * (now - last_t); last_t = now
        if kind == "arrive":
            if wip_limit is not None and len(queue) >= wip_limit:
                backlog.append(c); deferred += 1; continue
            created.setdefault(c, now); in_system += 1
            if rng.random() < gate_reject_p:          # an automated gate bounces it
                gated += 1
                push(now + rng.expovariate(1 / 90), "resubmit", c)
                continue
            queue.append(c); start_reviews(now)
        elif kind == "resubmit":
            queue.append(c); start_reviews(now)
        elif kind == "reviewed":
            free += 1
            if rng.random() < rework_p:               # reviewer asks for changes
                push(now + rng.expovariate(1 / 120), "resubmit", c)
            else:
                merged_lead.append((now - created[c]) / 60); in_system -= 1
                if backlog:                            # pull one held change in
                    b = backlog.pop(0); created.setdefault(b, now); in_system += 1
                    queue.append(b)
            start_reviews(now)
    lam = len(merged_lead) / (t_end / 60)              # merges per hour
    L = area / t_end                                   # mean changes in system
    W = statistics.mean(merged_lead) if merged_lead else 0.0
    p90 = sorted(merged_lead)[int(0.9 * len(merged_lead))] if merged_lead else 0.0
    busy = reviews * review_min / (reviewers * t_end)
    return dict(name=name, offered=arrivals_per_day, merged=len(merged_lead) / DAYS,
                lead=W / 8, p90=p90 / 8, open=len(queue) + len(backlog), util=min(busy, 1.0),
                little=(L, lam * W), gated=gated)

CONFIGS = [
    # name, arrivals/day, reviewers, minutes per review, rework probability, extras
    ("A people only",           12, 2, 50, 0.25, {}),
    ("B agents, same review",   36, 2, 50, 0.35, {}),
    ("C agents, +1 reviewer",   36, 3, 50, 0.35, {}),
    ("D agents, gates first",   36, 2, 35, 0.15, {"gate_reject_p": 0.30}),
    ("E D + WIP limit 8",       36, 2, 35, 0.15, {"gate_reject_p": 0.30, "wip_limit": 8}),
    ("F gates, generate 22/d",  22, 2, 35, 0.15, {"gate_reject_p": 0.30, "wip_limit": 8}),
]

if __name__ == "__main__":
    print(f"{'config':<24}{'offered/d':>10}{'merged/d':>10}{'lead d':>8}{'p90 d':>7}"
          f"{'open@end':>9}{'review util':>12}")
    for name, a, r, m, rw, extra in CONFIGS:
        s = simulate(name, a, r, m, rw, **extra)
        print(f"{s['name']:<24}{s['offered']:>10}{s['merged']:>10.1f}{s['lead']:>8.1f}"
              f"{s['p90']:>7.1f}{s['open']:>9}{s['util']:>11.0%}")
    s = simulate(*CONFIGS[0][:5])
    L, lw = s["little"]
    print(f"\nLittle's law check (config A): L = {L:.2f} changes in system; "
          f"lambda x W = {lw:.2f}")
