"""Listing 17.2: one long prompt versus an initializer plus one-feature coding sessions.

A deterministic simulation of migrating the 61 reports in reports.py. No model is called; the 'agent' follows
scripted habits taken from the failure modes Anthropic reported for long-running agents (Young, 2025):
  - given the whole job, it works on several reports at once and runs out of context mid-way;
  - after a reset it surveys the tree, sees progress, and counts a touched report as done;
  - it declares the job finished when most reports look touched;
  - it trusts unit tests and never runs the end-to-end snapshot comparison unless the harness does.
Run: python3 longrun.py"""
from reports import reports
from cost_model import FIXED, PER_TURN_IN, PER_TURN_OUT, BEARINGS, gbp

SESSION_TURNS = 55        # turns before the context forces compaction or a reset (Ch 5 numbers, rounded)
ITEM_BOUND = 40           # two-phase: turns one coding session may spend on its one report
MAX_ATTEMPTS = 3          # two-phase: then the report goes to the dead letter

def tokens(turns, start):
    tin = sum(start + t * (PER_TURN_IN + PER_TURN_OUT) for t in range(turns)); return tin, turns * PER_TURN_OUT

def one_prompt(R):
    """'Migrate every report in reporting/ to ReportSpec. Keep going until done.'"""
    left = {r["name"]: r["turns"] for r in R}; touched, claimed = set(), set()
    sessions = turns_total = tin = tout = 0
    while True:
        sessions += 1; t = 0; active = []
        tin_s, tout_s = tokens(SESSION_TURNS, FIXED); tin += tin_s; tout += tout_s
        # after a reset the agent surveys the workspace: anything touched looks done to it
        claimed |= touched
        todo = [r for r in R if r["name"] not in claimed]
        if sessions > 1 and len(claimed) >= 0.85 * len(R): break           # "most of it is done": declares the job finished
        if not todo: break
        while t < SESSION_TURNS and (todo or active):
            while len(active) < 3 and todo: active.append(todo.pop(0))     # one-shotting: three reports in flight
            for r in list(active):
                if t >= SESSION_TURNS: break
                left[r["name"]] -= 1; t += 1; touched.add(r["name"])
                if left[r["name"]] <= 0: claimed.add(r["name"]); active.remove(r)
        turns_total += t
        if sessions > 40: break
    true_done = [r for r in R if left[r["name"]] <= 0 and not r["hidden"] and not r["poison"]]
    half = [r for r in R if 0 < left[r["name"]] < r["turns"]]
    return {"sessions": sessions, "turns": turns_total, "claimed": len(claimed), "true": len(true_done),
            "false_claims": len(claimed) - len(true_done), "half_done": len(half), "dead": 0,
            "never_started": sum(1 for r in R if left[r["name"]] == r["turns"]), "gbp": gbp(tin, tout)}

def two_phase(R):
    """Session 1 (initializer) writes feature_list.json (61 entries, passes: false), init.sh and PROGRESS.md.
    Every later session: bearings + smoke test, ONE report, the harness runs the snapshot comparison and alone
    flips passes; commit on pass, revert to the last commit otherwise (the clean-state rule)."""
    feats = {r["name"]: {"passes": False, "attempts": 0} for r in R}
    tin, tout = tokens(12, FIXED); sessions, turns_total, dead = 1, 12, []
    for r in R:
        f = feats[r["name"]]
        while not f["passes"] and f["attempts"] < MAX_ATTEMPTS:
            sessions += 1; f["attempts"] += 1
            need = r["turns"] + (6 if r["hidden"] and f["attempts"] == 1 else 0)   # the snapshot diff sends it back once
            used = 4 + min(need, ITEM_BOUND)                                       # 4 setup turns: pwd, PROGRESS.md, feature list + git log, smoke test
            a, b = tokens(used, FIXED + BEARINGS); tin += a; tout += b; turns_total += used
            snapshot_ok = not r["poison"] and not (r["hidden"] and f["attempts"] == 1) and need <= ITEM_BOUND
            if snapshot_ok: f["passes"] = True                                    # commit; the harness flips passes
            # else: git checkout -- . ; note in PROGRESS.md ; the next session starts clean
        if not f["passes"]: dead.append(r["name"])
    true = sum(f["passes"] for f in feats.values())
    return {"sessions": sessions, "turns": turns_total, "claimed": true, "true": true, "false_claims": 0,
            "half_done": 0, "dead": len(dead), "dead_names": dead, "never_started": 0, "gbp": gbp(tin, tout)}

if __name__ == "__main__":
    R = reports()
    print(f"61 reports, {sum(r['turns'] for r in R)} turns of real work; {sum(r['hidden'] for r in R)} with a defect only the snapshot comparison sees; 1 poison (ar_ageing)\n")
    print(f"{'harness':28} {'sessions':>8} {'turns':>6} {'claimed':>7} {'really done':>11} {'false':>5} {'half-done':>9} {'not started':>11} {'dead':>4} {'£':>7} {'£/done':>6}")
    for label, fn in (("one prompt, keep going", one_prompt), ("initializer + 1 per session", two_phase)):
        o = fn(R)
        print(f"{label:28} {o['sessions']:>8} {o['turns']:>6} {o['claimed']:>7} {o['true']:>11} {o['false_claims']:>5} {o['half_done']:>9} {o['never_started']:>11} {o['dead']:>4} {o['gbp']:>7.2f} {o['gbp']/o['true']:>6.2f}")
        if o.get("dead_names"): print(f"{'':28} dead letter: {', '.join(o['dead_names'])}")
