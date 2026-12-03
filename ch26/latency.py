"""Latency is a cost too (Listing 26.9). The intraday screen's 'why is this payment waiting?' button: a classify
step and an explain step, under four policies. Latency distributions, failure rates and token counts are ILLUSTRATIVE;
prices come from prices.py.
usage: python3 latency.py"""
import random, statistics
import prices

MEDIAN_MS = {"small": 350, "mid": 900, "large": 2000}     # per call, lognormal with sigma 0.45
FAIL = {"mid": 0.08, "large": 0.01}                        # explanation fails the validator (cites a rule that did not fire)
TOKENS = {"classify": (900, 20), "explain": (3200, 220)}
TARGET_MS = 3000

def call(rnd, tier):
    return MEDIAN_MS[tier] * rnd.lognormvariate(0, 0.45)

def explanation(rnd, policy):
    ms = cost = 0.0
    c_tier = "large" if policy == "all large" else "small"
    ms += call(rnd, c_tier); cost += prices.call_cost(c_tier, *TOKENS["classify"])
    if policy == "all large":
        ms += call(rnd, "large"); cost += prices.call_cost("large", *TOKENS["explain"]); return ms, cost
    t_mid = call(rnd, "mid"); cost += prices.call_cost("mid", *TOKENS["explain"])
    failed = rnd.random() < FAIL["mid"]
    if policy == "table" or not failed and policy != "table + ladder + hedge":
        return ms + t_mid, cost
    if policy == "table + ladder":                          # validator fails -> rerun on large after the mid call returns
        return ms + t_mid + call(rnd, "large"), cost + prices.call_cost("large", *TOKENS["explain"])
    # hedge: if mid has not answered by 1,200 ms, start large in parallel and take the first valid answer
    if t_mid <= 1200 and not failed:
        return ms + t_mid, cost
    t_large = 1200 + call(rnd, "large") if t_mid > 1200 else t_mid + call(rnd, "large")
    cost += prices.call_cost("large", *TOKENS["explain"])
    done = min(t_mid, t_large) if not failed else t_large
    return ms + done, cost

def pct(xs, p):
    return sorted(xs)[int(p * (len(xs) - 1))]

if __name__ == "__main__":
    print(f"{'policy':24s} {'p50 ms':>7s} {'p95 ms':>7s} {'p99 ms':>7s} {'>3 s':>6s} {'pence/explanation':>18s}  wrong")
    for policy in ("all large", "table", "table + ladder", "table + ladder + hedge"):
        rnd = random.Random(2030); ms, gbp = [], []
        for _ in range(20_000):
            m, c = explanation(rnd, policy); ms.append(m); gbp.append(c)
        wrong = FAIL["large"] if policy == "all large" else (FAIL["mid"] if policy == "table" else FAIL["mid"] * FAIL["large"])
        print(f"{policy:24s} {pct(ms, .5):7.0f} {pct(ms, .95):7.0f} {pct(ms, .99):7.0f} "
              f"{sum(m > TARGET_MS for m in ms) / len(ms):6.1%} {100 * statistics.mean(gbp):18.3f}  {wrong:5.2%}")
