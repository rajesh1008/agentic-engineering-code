"""Listing 26.2: four routing policies for the dispute desk, replayed on 2,000 synthetic disputes (seed 2026).

Each dispute is eight steps (the desk's July 2030 shape). Each step has a kind and, per dispute, a difficulty (easy / hard). A model tier solves a
step with a probability that depends on tier and difficulty (assumed, not measured). A validator catches a failed
step with probability VALIDATOR_RECALL[kind]; uncaught failures are silent and the dispute is wrong. Escalation
re-runs a caught failure one tier up with the failure fed forward.
"""
import random
from prices import call_cost

STEPS = [  # kind, in_tokens, out_tokens, share of disputes where this step is hard
    ("classify", 9000, 60, 0.04), ("extract", 14000, 400, 0.06), ("extract", 14000, 400, 0.06),
    ("extract", 14000, 400, 0.06), ("reason", 22000, 900, 0.30), ("reason", 22000, 900, 0.30),
    ("draft", 18000, 700, 0.15), ("summarise", 9000, 250, 0.03)]
P_SOLVE = {  # tier -> (easy, hard)   assumed for the lab
    "small": (0.985, 0.55), "mid": (0.992, 0.80), "large": (0.996, 0.95)}
VALIDATOR_RECALL = {"classify": 0.95, "extract": 0.97, "reason": 0.60, "draft": 0.85, "summarise": 0.50}
LADDER = ["small", "mid", "large"]
CACHE_SHARE = 0.62

POLICIES = {
    "all large":       {k: "large" for k in ("classify", "extract", "reason", "draft", "summarise")},
    "all small":       {k: "small" for k in ("classify", "extract", "reason", "draft", "summarise")},
    "static table":    {"classify": "small", "extract": "small", "reason": "large", "draft": "mid", "summarise": "small"},
    "table + ladder":  {"classify": "small", "extract": "small", "reason": "large", "draft": "mid", "summarise": "small"},
    "large + retry":   {k: "large" for k in ("classify", "extract", "reason", "draft", "summarise")},
    "kestrel v2":      {"classify": "small", "extract": "small", "reason": "large", "draft": "mid", "summarise": "mid"},
}

def step_cost(tier, tin, tout, extra_in=0):
    read = int(tin * CACHE_SHARE)
    return call_cost(tier, tin - read + extra_in, tout, read, 0)

def run(policy, n=2000, seed=2026, ladder=False, retry_top=False):
    rnd = random.Random(seed); ok = silent = escalations = 0; cost = 0.0; calls = {"small": 0, "mid": 0, "large": 0}
    for _ in range(n):
        good = True
        for kind, tin, tout, p_hard in STEPS:
            hard = rnd.random() < p_hard; tier = POLICIES[policy][kind]
            draws = [rnd.random() for _ in range(4)]; catches = [rnd.random() for _ in range(4)]
            i = LADDER.index(tier); attempt = 0; extra = 0; retried = False
            while True:
                t = LADDER[i]; calls[t] += 1; cost += step_cost(t, tin, tout, extra)
                solved = draws[attempt] < P_SOLVE[t][1 if hard else 0]
                if solved: break
                caught = catches[attempt] < VALIDATOR_RECALL[kind]
                if ladder and caught and i < len(LADDER) - 1:
                    i += 1; attempt += 1; escalations += 1; extra = 600   # failure reason fed forward
                    continue
                if retry_top and caught and not retried and i == len(LADDER) - 1:
                    attempt += 1; escalations += 1; extra = 600; retried = True   # top tier, once, failure fed forward
                    continue
                good = False
                if not caught: silent += 1
                break
        ok += good
    return dict(policy=policy, ok=ok / n, cost=cost / n, per_success=cost / ok if ok else float("inf"),
                silent=silent, escalations=escalations, calls=calls)

def main():
    print(f"{'policy':15} {'correct':>8} {'GBP/dispute':>12} {'GBP/correct':>12} {'silent fails':>13} {'escalations':>12}  calls s/m/l")
    res = []
    for p in POLICIES:
        r = run(p, ladder=p in ("table + ladder", "kestrel v2"), retry_top=p in ("large + retry", "kestrel v2")); res.append(r)
        c = r["calls"]
        print(f"{p:15} {r['ok']:>8.1%} {r['cost']:>12.4f} {r['per_success']:>12.4f} {r['silent']:>13} {r['escalations']:>12}  "
              f"{c['small']}/{c['mid']}/{c['large']}")
    base = res[0]
    for r in res[1:]:
        print(f"{r['policy']:15} vs all large: cost {r['cost']/base['cost']-1:+.0%}, correct {100*(r['ok']-base['ok']):+.1f} points")
    return res

if __name__ == "__main__":
    main()
