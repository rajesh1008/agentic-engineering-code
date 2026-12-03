"""Listing 16.1: the Ralph loop, bare and bounded. State lives on disk (a plan and a progress log); each iteration is a
fresh agent that does ONE item. The 'agent' is scripted: items pass on a fixed attempt, and one item can never pass
(a test that fails for reasons no edit to the repo will change: Johnson's poison message). Costs are illustrative.
Run: python3 ralph.py"""
import json, os, shutil

PLAN = [("normalise IBANs in importers/iban.py", 1), ("add camt.053 BkTxCd mapping", 2),
        ("test for negative CdtDbtInd", 1), ("fix flaky test_settlement_window (needs the bank's clock)", None),
        ("rename MatchRule.weight to score", 1), ("docstring pass on matching/rules.py", 1)]
COST_PER_ITERATION = 0.45          # GBP: one fresh session reads the prompt, plan, progress and charter
LUNCH_MINUTES, MIN_PER_ITERATION = 60, 0.9

def fresh(dirname):
    shutil.rmtree(dirname, ignore_errors=True); os.makedirs(dirname)
    json.dump([{"item": t, "passes_on": n, "attempts": 0, "status": "todo"} for t, n in PLAN],
              open(f"{dirname}/fix_plan.json", "w"), indent=1)
    open(f"{dirname}/progress.txt", "w").close()

def one_iteration(dirname, bounded):
    """What `cat PROMPT.md | agent` does once: read state from disk, take the first open item, try it, write back."""
    plan = json.load(open(f"{dirname}/fix_plan.json"))
    todo = [p for p in plan if p["status"] == "todo"]
    if not todo: return "empty"
    item = todo[0]; item["attempts"] += 1
    passed = item["passes_on"] is not None and item["attempts"] >= item["passes_on"]
    if passed: item["status"] = "done"; note = "done"
    elif bounded and item["attempts"] >= 3: item["status"] = "blocked"; note = "BLOCKED after 3 attempts -> dead letter"
    else: note = "failed; will retry"
    with open(f"{dirname}/progress.txt", "a") as f: f.write(f"{item['item'][:44]:44}  attempt {item['attempts']}: {note}\n")
    json.dump(plan, open(f"{dirname}/fix_plan.json", "w"), indent=1)
    return "ok"

def run(bounded):
    d = "work_ralph_bounded" if bounded else "work_ralph_bare"; fresh(d)
    i = 0; minutes = 0.0
    while True:                                   # while :; do cat PROMPT.md | agent ; done
        if bounded and (i >= 20 or i * COST_PER_ITERATION >= 6.00): stop = "bound"; break
        if minutes >= LUNCH_MINUTES: stop = "someone came back from lunch"; break
        r = one_iteration(d, bounded); i += 1; minutes += MIN_PER_ITERATION
        if r == "empty": stop = "plan exhausted"; i -= 1; break
    plan = json.load(open(f"{d}/fix_plan.json"))
    log = open(f"{d}/progress.txt").read().splitlines()
    print(f"{'bounded' if bounded else 'bare'}: {i} iterations, £{i * COST_PER_ITERATION:.2f}, stopped: {stop}")
    print(f"  done {sum(p['status'] == 'done' for p in plan)}, blocked {sum(p['status'] == 'blocked' for p in plan)}, "
          f"still open {sum(p['status'] == 'todo' for p in plan)}; progress.txt has {len(log)} lines; last 3:")
    for line in log[-3:]: print("   " + line)

if __name__ == "__main__":
    run(bounded=False); run(bounded=True)
