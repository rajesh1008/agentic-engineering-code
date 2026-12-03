"""Five context strategies on one synthetic long task. Stdlib only, deterministic.

The task: 300 steps of a migration. Six standing constraints are given in the opening brief. Twenty facts are
discovered along the way (in tool output) and each is needed again later. A strategy decides what stays in the
window. At each step that needs a fact or touches a constraint, the scripted agent gets it right only if the item is
still in the window AND it attends to it; attention falls as the window fills (RECALL below).

RECALL and the summariser's keep rates are ASSUMPTIONS, not measurements. Change them and re-run: the point of the
lab is to see the mechanics (what each strategy keeps, and what it costs), not to estimate any real model.
Run: python3 compaction_sim.py
"""
import random, json

WINDOW, FIXED, STEPS, SEEDS = 200_000, 30_500, 300, 40
CACHED_PRICE = 0.1          # cached input costs a tenth of uncached (the ratio Manus reports for one provider)

def recall(u):              # ASSUMPTION: near-perfect attention under 25%, sliding to 0.55 at a full window
    return 0.99 if u <= 0.25 else 0.99 - (u - 0.25) * (0.44 / 0.75)

STRATEGIES = {
    #  name:                 trigger  how  fact_keep constraint_keep mask_every (0 = never)
    "none (sliding window)": (1.00, "drop",    0.0, 0.0, 0),
    "auto-compact at 90%":   (0.90, "summary", 0.5, 0.6, 0),
    "focused at 60% + pins": (0.60, "summary", 0.9, 1.0, 0),
    "+ mask every turn":     (0.60, "summary", 0.9, 1.0, 1),
    "+ mask every 8 turns":  (0.60, "summary", 0.9, 1.0, 8),
    "reset + handoff/phase": (None, "reset",   0.95, 1.0, 0),
}

def run(name, seed):
    trig, how, fkeep, ckeep, mask = STRATEGIES[name]
    rnd = random.Random(seed)
    disc = sorted(rnd.sample(range(10, 250), 20))                    # step a fact appears in tool output
    need = {i: rnd.randint(d + 15, min(d + 140, STEPS - 1)) for i, d in enumerate(disc)}
    touch = sorted(rnd.sample(range(20, STEPS), 36))                 # steps touching a constrained area
    ctx = [("brief", 900, "c")]                                      # (id, tokens, kind) in window order
    prev, billed, peak, hits, misses, viol, events = [], 0.0, 0.0, 0, 0, 0, 0
    for s in range(STEPS):
        out = rnd.randint(300, 1_700)
        ctx.append((f"a{s}", rnd.randint(150, 400), "a"))
        ctx.append((f"t{s}", out, "t"))
        if s in disc:
            ctx.append((f"f{disc.index(s)}", 0, "f"))                 # the fact rides inside this tool output
        if mask and s % mask == 0:                     # masking rewrites history; batching it protects the cache
            ctx = [(i, 40, "m") if k == "t" and int(i[1:]) < s - 3 else (i, n, k) for i, n, k in ctx]
        used = sum(n for _, n, _ in ctx) + FIXED
        phase_end = how == "reset" and s % 50 == 49
        if phase_end or (trig and used >= trig * WINDOW):
            events += 1
            if how == "drop":
                while sum(n for _, n, _ in ctx) + FIXED > 0.95 * WINDOW:
                    ctx.pop(0)
            else:
                keep_last = 0 if how == "reset" else 20
                head, tail = ctx[:-keep_last] if keep_last else ctx, ctx[-keep_last:] if keep_last else []
                kept = [(i, n, k) for i, n, k in head if (k == "f" and rnd.random() < fkeep) or
                        (k == "c" and rnd.random() < ckeep)]
                note = ("handoff" if how == "reset" else "summary", 2_500 if how == "reset" else 5_800, "s")
                ctx = [x for x in kept if x[2] == "c"] + [note] + [x for x in kept if x[2] == "f"] + tail
            used = sum(n for _, n, _ in ctx) + FIXED
        u = used / WINDOW; peak = max(peak, u)
        ids = [i for i, _, _ in ctx]
        same = 0                                                      # cached prefix vs the previous call
        while same < min(len(prev), len(ids)) and prev[same] == ids[same]:
            same += 1
        cached = FIXED + sum(n for _, n, _ in ctx[:same])
        billed += cached * CACHED_PRICE + (used - cached)
        prev = ids
        for i, d in need.items():
            if d == s:
                ok = f"f{i}" in ids and rnd.random() < recall(u)
                hits += ok; misses += not ok
        if s in touch:
            viol += not ("brief" in ids and rnd.random() < recall(u))
    return dict(peak=peak, billed=billed / 1e6, recall=hits / (hits + misses), viol=viol, events=events)

def main():
    results = {}
    print(f"{STEPS} steps, {SEEDS} seeds, window {WINDOW:,}, fixed load {FIXED:,}\n")
    print(f"{'strategy':<24}{'peak':>6}{'billed':>9}{'facts ok':>10}{'violations':>12}{"events":>8}")
    for name in STRATEGIES:
        rs = [run(name, seed) for seed in range(SEEDS)]
        avg = {k: sum(r[k] for r in rs) / SEEDS for k in rs[0]}
        results[name] = avg
        print(f"{name:<24}{avg['peak']:>6.0%}{avg['billed']:>8.2f}M{avg['recall']:>10.0%}"
              f"{avg['viol']:>9.1f}/36{avg['events']:>8.1f}")
    print("\nbilled = input-token cost in uncached-token equivalents (cached prefix at 0.1x)")
    json.dump(results, open("compaction_out.json", "w"), indent=1)

if __name__ == "__main__":
    main()
