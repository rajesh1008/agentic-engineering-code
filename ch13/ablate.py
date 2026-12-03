"""Listing 13.2: leave-one-out ablation of the harness, then pairs that overlap, on two model versions.
usage: python3 ablate.py            (writes ablation_out.json for Figure 13.1)"""
import json, itertools
import harness_mini as H

TASKS = H.make_tasks(600, "suite")        # the ticket mix of the last six months, synthetic


def score(r):
    return r["pass"], r["escaped_per_100"], r["tokens"], r["minutes"]


def verdict(full, cut, fires):
    dp, de = cut["pass"] - full["pass"], cut["escaped_per_100"] - full["escaped_per_100"]
    if fires == 0:
        return "NEVER FIRED"
    if de >= 0.5 or dp <= -0.01:
        return "LOAD-BEARING"
    if cut["minutes"] > full["minutes"] + 0.2:
        return "KEEP: catches earlier"
    return "COST ONLY"


def ablate(model):
    ctl = H.kestrel_controls()
    full = H.evaluate(TASKS, ctl, model)
    rows = []
    for c in ctl:
        cut = H.evaluate(TASKS, [x for x in ctl if x is not c], model)
        rows.append({"control": c.name, "kind": c.kind, "layer": c.layer, "fires": full["fires"].get(c.name, 0),
                     "d_pass": round(100 * (cut["pass"] - full["pass"]), 1),
                     "d_escaped": round(cut["escaped_per_100"] - full["escaped_per_100"], 2),
                     "saves_min": round(full["minutes"] - cut["minutes"], 1),
                     "saves_ktok": round((full["tokens"] - cut["tokens"]) / 1000, 1),
                     "verdict": verdict(full, cut, full["fires"].get(c.name, 0) if c.kind != "guide" else -1)})
    # guides never "fire"; judge them on outcome only
    for r in rows:
        if r["kind"] == "guide":
            r["fires"] = "-"
            if r["d_escaped"] >= 0.5 or r["d_pass"] <= -1.0:
                r["verdict"] = "LOAD-BEARING"
            elif r["saves_min"] < -0.2:
                r["verdict"] = "KEEP: prevents rework"
            else:
                r["verdict"] = "COST ONLY"
    # pairs among the non-load-bearing controls that catch the same kind
    soft = [c for c in ctl if c.kind != "guide" and not any(r["control"] == c.name and r["verdict"] == "LOAD-BEARING" for r in rows)]
    pairs = []
    for a, b in itertools.combinations(soft, 2):
        if not set(a.catches) & set(b.catches):
            continue
        cut = H.evaluate(TASKS, [x for x in ctl if x is not a and x is not b], model)
        de = cut["escaped_per_100"] - full["escaped_per_100"]
        if de >= 0.5:
            pairs.append({"a": a.name, "b": b.name, "d_escaped": round(de, 2)})
    return full, rows, pairs


if __name__ == "__main__":
    out = {}
    for model in ("m1", "m2"):
        full, rows, pairs = ablate(model)
        out[model] = {"full": {k: v for k, v in full.items() if k != "runs"}, "rows": rows, "pairs": pairs}
    m1, m2 = out["m1"], out["m2"]
    f = m1["full"]
    print(f"model m1, {f['n']} tasks, all controls: pass {100*f['pass']:.1f}%  escaped/100 {f['escaped_per_100']:.2f}  "
          f"tokens/task {f['tokens']/1000:.1f}k  minutes/task {f['minutes']:.1f}")
    print(f"{'control removed':40} {'fires':>5} {'dPass':>6} {'dEsc':>6} {'-min':>5} {'-ktok':>6}  verdict")
    for r in m1["rows"]:
        print(f"{r['control']:40} {str(r['fires']):>5} {r['d_pass']:>6} {r['d_escaped']:>6} {r['saves_min']:>5} {r['saves_ktok']:>6}  {r['verdict']}")
    print("pairs that are load-bearing together:")
    for p in m1["pairs"]:
        print(f"  {p['a']} + {p['b']}: escaped/100 +{p['d_escaped']}")
    f = m2["full"]
    print(f"\nmodel m2 (July), same tasks, all controls: pass {100*f['pass']:.1f}%  escaped/100 {f['escaped_per_100']:.2f}  "
          f"tokens/task {f['tokens']/1000:.1f}k  minutes/task {f['minutes']:.1f}")
    print("verdicts that change on m2:")
    for a, b in zip(m1["rows"], m2["rows"]):
        if a["verdict"] != b["verdict"]:
            print(f"  {a['control']:40} {a['verdict']:22} -> {b['verdict']}  (dEsc {b['d_escaped']})")
    json.dump(out, open("ablation_out.json", "w"), indent=1)
