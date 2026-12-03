"""Listing 17.9: two loops, one vendor account, a rate limit at 02:00 (illustrative).

kbg (3 sessions) and the dependency loop (9 sessions) share one account whose limit is 400,000 uncached input
tokens per minute, enforced as a token bucket. Every call sends ASSUMED 28,000-45,000 input tokens and takes 15-40 s;
a session thinks for 5 s between calls. A refused call (HTTP 429) costs nothing but time. Four client policies:
  retry-now   : retry one second after a 429
  backoff     : capped exponential backoff, 2^n seconds up to 64, no jitter
  full-jitter : sleep a random time between 0 and the capped backoff (AWS Architecture Blog, 'Exponential Backoff
                and Jitter')
  semaphore   : a shared limiter in front of the account: a call waits until the bucket can take it (Johnson,
                Harness Engineering, Ch 40: 'a semaphore sized to the API's rate limit')
  quota       : the same limiter with the minute split per loop, half each (the ceiling moved up a layer)
One simulated hour, seeded. Run: python3 backpressure.py"""
import random, statistics

LIMIT_PER_MIN, SESSIONS, HOUR = 400_000, {"kbg": 3, "deps": 9}, 3600

def simulate(policy, seed=202):
    rng = random.Random(seed)
    share = {"kbg": 0.5, "deps": 0.5} if policy == "quota" else None
    cap_of = (lambda loop: LIMIT_PER_MIN * share[loop]) if share else (lambda loop: LIMIT_PER_MIN)
    buckets = {loop: cap_of(loop) for loop in SESSIONS} if share else {"all": LIMIT_PER_MIN}
    agents = []
    for loop, n in SESSIONS.items():
        for i in range(n):
            agents.append({"loop": loop, "next": rng.randint(0, 30), "busy_until": 0, "fails": 0,
                           "size": rng.randint(28_000, 45_000), "waited": 0, "asked_at": None})
    done = {"kbg": 0, "deps": 0}; refused = 0; waits = []
    for t in range(HOUR):
        for k in buckets:
            full = LIMIT_PER_MIN * share[k] if share else LIMIT_PER_MIN
            buckets[k] = min(full, buckets[k] + full / 60)
        order = list(range(len(agents))); rng.shuffle(order)
        for i in order:
            a = agents[i]
            if t < a["busy_until"] or t < a["next"]:
                continue
            if a["asked_at"] is None: a["asked_at"] = t
            k = a["loop"] if share else "all"
            if buckets[k] >= a["size"]:
                buckets[k] -= a["size"]; dur = rng.randint(15, 40)
                a["busy_until"] = t + dur; a["next"] = t + dur + 5
                waits.append(t - a["asked_at"]); a["asked_at"] = None
                done[a["loop"]] += 1; a["fails"] = 0; a["size"] = rng.randint(28_000, 45_000)
            elif policy in ("semaphore", "quota"):
                a["next"] = t + 1          # waits in the limiter's queue; no request leaves the building
            else:
                refused += 1; a["fails"] += 1
                cap = min(64, 2 ** a["fails"])
                delay = {"retry-now": 1, "backoff": cap, "full-jitter": rng.uniform(0, cap)}[policy]
                a["next"] = t + max(1, int(round(delay)))
    return done, refused, waits

if __name__ == "__main__":
    print(f"ASSUMED: limit {LIMIT_PER_MIN:,} input tokens/min; sessions {SESSIONS}; 28-45k tokens and 15-40 s per call; one hour\n")
    print(f"  {'policy':<12} {'calls done':>10} {'kbg':>5} {'deps':>5} {'429s':>6} {'wait p50 s':>10} {'wait p95 s':>10}")
    for p in ("retry-now", "backoff", "full-jitter", "semaphore", "quota"):
        done, refused, waits = simulate(p)
        w = sorted(waits)
        print(f"  {p:<12} {sum(done.values()):>10} {done['kbg']:>5} {done['deps']:>5} {refused:>6} "
              f"{statistics.median(w):>10.0f} {w[int(0.95 * len(w))]:>10.0f}")
    SESSIONS["deps"] = 3
    print("\nSame hour with the dependency loop capped at 3 sessions (kbg unchanged):")
    for p in ("retry-now", "semaphore"):
        done, refused, waits = simulate(p); w = sorted(waits)
        print(f"  {p:<12} {sum(done.values()):>10} {done['kbg']:>5} {done['deps']:>5} {refused:>6} "
              f"{statistics.median(w):>10.0f} {w[int(0.95 * len(w))]:>10.0f}")
