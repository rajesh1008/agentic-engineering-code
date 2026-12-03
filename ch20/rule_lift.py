"""Listing 20.6: does each line of the importer skill earn its place? A charter eval (Johnson Ch30): hold the agent
and model fixed, remove one line at a time, rerun the 48 tickets k = 5 times, and compare paired with the full skill.
An A/A run (the full skill against itself, new trial seeds) gives the noise floor.

The stand-in agent is scripted: each ticket has a latent pass rate, and each skill line shifts it on the tickets whose
features it touches (effects printed below, all assumptions). The ablation design, paired bootstrap and the reading
are real. Kestrel case, March 2029; illustrative. Standard library only."""
import random

K, N, REPS = 5, 48, 4000
# skill line: (tokens, {feature: effect on pass probability when the line is present})
LINES = {
    "L1 read the separator from the header": (38, {"all": 0.00}),
    "L2 run the guess on both samples, fix what fails": (61, {"all": 0.11}),
    "L3 DR/CR flags carry the sign": (44, {"drcr": 0.22}),
    "L4 prefer ISO 8601 if ambiguous (27 Feb)": (29, {"ambiguous": 0.05, "yyyymmdd": -0.55}),
    "L4n prefer ISO 8601 if ambiguous, separators only": (35, {"ambiguous": 0.05}),
    "L5 stop at blank line only if samples show a footer": (52, {"footer": 0.12}),
    "L6 use the shared amount parser": (31, {"all": 0.01}),
    "L7 write the parser's tests first": (27, {"all": 0.02}),
}
BASE = ["L1 read the separator from the header", "L2 run the guess on both samples, fix what fails",
        "L3 DR/CR flags carry the sign", "L4n prefer ISO 8601 if ambiguous, separators only",
        "L5 stop at blank line only if samples show a footer", "L6 use the shared amount parser",
        "L7 write the parser's tests first"]


def tickets(seed=2029):
    rnd = random.Random(seed)
    out = []
    for i in range(N):
        f = {"all"}
        if rnd.random() < 0.25: f.add("drcr")
        if rnd.random() < 0.30: f.add("ambiguous")
        if i in (5, 13, 21, 29): f.add("yyyymmdd")  # 4 development tickets, as in the case
        if rnd.random() < 0.20: f.add("footer")
        out.append(dict(id=f"KES-{1350 + i}", feats=f, raw=rnd.uniform(0.56, 1.0)))
    return out


def p_pass(t, lines):
    p = t["base"]
    for ln in lines:
        for feat, eff in LINES[ln][1].items():
            if feat in t["feats"]:
                p += eff
    return min(0.98, max(0.02, p))


def latent(ts):
    """Each ticket's rate WITH the full skill is drawn so the suite lands near the recorded 0.78;
    its base rate is that minus the effects of the lines it has."""
    for t in ts:
        full = sum(e for ln in BASE for f, e in LINES[ln][1].items() if f in t["feats"])
        t["base"] = t["raw"] - 0.05 - full
    return ts


def true_lift(ts, name):
    """What the stand-in's assumptions say the comparison should find (unknowable for a real agent)."""
    if name.startswith("L4 (27 Feb"):
        alt = [x if not x.startswith("L4n") else "L4 prefer ISO 8601 if ambiguous (27 Feb)" for x in BASE]
        return sum(p_pass(t, alt) - p_pass(t, BASE) for t in ts) / len(ts)
    return sum(p_pass(t, BASE) - p_pass(t, [x for x in BASE if x != name]) for t in ts) / len(ts)


def run(ts, lines, seed):
    rnd = random.Random(seed)
    return {t["id"]: sum(rnd.random() < p_pass(t, lines) for _ in range(K)) / K for t in ts}


def paired_diff(a, b, ids, seed=7):
    d = [a[i] - b[i] for i in ids]
    mean = sum(d) / len(d)
    rnd = random.Random(seed)
    boots = sorted(sum(d[rnd.randrange(len(d))] for _ in d) / len(d) for _ in range(REPS))
    return mean, boots[int(0.025 * REPS)], boots[int(0.975 * REPS) - 1]


def main():
    ts = latent(tickets())
    ids = [t["id"] for t in ts]
    full = run(ts, BASE, seed=1)
    print(f"full skill: pass@1 {sum(full.values()) / N:.2f} on {N} tickets, k = {K}\n")
    aa = paired_diff(run(ts, BASE, seed=2), full, ids)
    print(f"{'A/A (full vs full, new seeds)':52}{aa[0]:+.3f}  [{aa[1]:+.3f}, {aa[2]:+.3f}]  noise floor\n")
    print(f"{'line removed':52}{'lift':>6}  {'95% interval':16}{'true':>6}{'tokens':>7}  reading")
    variants = [(ln, [x for x in BASE if x != ln]) for ln in BASE]
    variants.append(("L4 (27 Feb wording) instead of L4n", None))
    for n_, (name, lines) in enumerate(variants):
        full = run(ts, BASE, seed=100 + n_)             # each comparison reruns both arms (fresh trials)
        if lines is None:
            alt = [x if x != "L4n prefer ISO 8601 if ambiguous, separators only" else "L4 prefer ISO 8601 if ambiguous (27 Feb)"
                   for x in BASE]
            r = run(ts, alt, seed=200 + n_)
            m, lo, hi = paired_diff(r, full, ids)        # effect of swapping in the old wording
            tok = LINES["L4 prefer ISO 8601 if ambiguous (27 Feb)"][0]
        else:
            r = run(ts, lines, seed=200 + n_)
            m, lo, hi = paired_diff(full, r, ids)        # lift = full minus ablated
            tok = LINES[name][0]
        reading = ("earns its place" if lo > 0 else "harms" if hi < 0 else "within noise")
        print(f"{name[:52]:52}{m:+.3f}  [{lo:+.3f}, {hi:+.3f}]{true_lift(ts, name):+6.2f}{tok:>7}  {reading}")
    yy = [t["id"] for t in ts if "yyyymmdd" in t["feats"]]
    alt = [x if not x.startswith("L4n") else "L4 prefer ISO 8601 if ambiguous (27 Feb)" for x in BASE]
    r = run(ts, alt, seed=300)
    full = run(ts, BASE, seed=1)
    print(f"\nslice yyyymmdd ({len(yy)} tickets): full {sum(full[i] for i in yy) / len(yy):.2f}, "
          f"27 Feb wording {sum(r[i] for i in yy) / len(yy):.2f}")


if __name__ == "__main__":
    main()
