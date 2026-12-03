#!/usr/bin/env python3
"""Listing 11.2: check the gate ladder itself. Three questions, in order:
  1. placement  - does each gate sit on a layer it can afford? (budget per layer; no services on the fast layers)
  2. the fast layer, run for real on the fixture - silent when clean, one line per finding when not
  3. the ratchet - weekly p95 of the pre-commit hook from fixture/hook_timings.log (synthetic) against its budget
usage: python3 gate_ladder.py            writes ladder_out.json for Figure 11.2"""
import collections, datetime, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "gates.json")))
FAST = ("post-edit", "pre-commit")


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))]


def placement():
    print("1. placement")
    out = []
    for layer, budget in CFG["budgets"].items():
        gs = [g for g in CFG["gates"] if g["layer"] == layer]
        counted = [g["p95_s"] for g in gs if not g.get("accepted")] or [0]
        total = max(counted) if layer in CFG["parallel"] else sum(counted)
        b = f"{budget:>5} s" if budget else "    -  "
        how = "slowest" if layer in CFG["parallel"] else "sum    "
        print(f"   {layer:<10} {len(gs):>2} gates  {how} p95 {total:>6.1f} s  budget {b}")
        if budget and total > budget:
            out.append(f"gates.json:{layer} [LADDER-BUDGET] {layer} adds up to {total:.1f} s at p95 against {budget} s. "
                       f"Move the slowest gate down a layer or scope it to changed files")
        for g in gs:
            if g.get("accepted"):
                print(f"   accepted: {g['name']} ({g['p95_s']:.0f} s, needs {', '.join(g['needs'])}): {g['accepted']}")
            elif layer in FAST and g["needs"]:
                out.append(f"gates.json:{g['name']} [LADDER-PLACE] needs {', '.join(g['needs'])} but runs at {layer}. "
                           f"Fast layers run on the developer's or agent's machine without services; put it in CI "
                           f"unless the cost is deliberate and written down")
    print("\n".join("   " + o for o in out))
    return out


def run_fast():
    print("2. the fast layer, run on the fixture (pre-commit gates that have a command)")
    for g in CFG["gates"]:
        if "run" in g and g["layer"] == "pre-commit":
            t = time.perf_counter()
            r = subprocess.run([sys.executable, *g["run"]], cwd=HERE, capture_output=True, text=True)
            ms = (time.perf_counter() - t) * 1000
            lines = [l for l in r.stdout.splitlines() if "[" in l and not l.startswith("--")]
            print(f"   {g['name']:<20} exit {r.returncode}  {ms:6.0f} ms  {len(lines)} finding lines")


def ratchet():
    print("3. ratchet: pre-commit p95 by week (synthetic log), budget 30 s")
    per_commit = collections.defaultdict(lambda: [None, 0, {}])
    for line in open(os.path.join(HERE, "fixture", "hook_timings.log")):
        when, commit, check, ms = line.split()
        c = per_commit[commit.split("=")[1]]
        c[0] = datetime.date.fromisoformat(when[:10])
        c[1] += int(ms.split("=")[1])
        c[2][check.split("=")[1]] = int(ms.split("=")[1])
    weeks = collections.defaultdict(list)
    for day, total, checks in per_commit.values():
        weeks[day - datetime.timedelta(days=day.weekday())].append((total, checks))
    rows, out = [], []
    for wk in sorted(weeks):
        totals = [t for t, _ in weeks[wk]]
        worst = collections.Counter()
        for _, checks in weeks[wk]:
            for k, v in checks.items():
                worst[k] += v
        top = worst.most_common(1)[0][0]
        v = p95(totals) / 1000
        flag = "  OVER" if v > 30 else ""
        print(f"   w/c {wk}  commits {len(totals):>3}  p95 {v:5.1f} s  largest share: {top}{flag}")
        rows.append({"week": str(wk), "p95_s": round(v, 1), "commits": len(totals), "top": top})
        if v > 30:
            out.append(f"hook_timings.log:w/c {wk} [LADDER-RATCHET] pre-commit p95 {v:.1f} s > 30 s; {top} takes the "
                       f"largest share. Take it out, scope it, or move it to CI this week")
    print("\n".join("   " + o for o in out))
    return out, rows


if __name__ == "__main__":
    a = placement()
    run_fast()
    b, rows = ratchet()
    json.dump({"gates": CFG["gates"], "budgets": CFG["budgets"], "weeks": rows},
              open(os.path.join(HERE, "ladder_out.json"), "w"), indent=1)
    print(f"-- {len(a) + len(b)} ladder findings")
