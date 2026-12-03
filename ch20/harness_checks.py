"""Listing 20.10: the part of the harness an eval never reaches. Two checks that need no model.

1. Routing tests (Johnson Ch41): the importer loop's router is a pure function from the state after the verify step
   to the next node. Feed it one constructed state per branch and assert the destination. route_v1 is the router as
   written in 2027; route is the April 2029 fix.
2. A trace scorer (Johnson Ch46; Biswas Ch10 process metrics): score how each Listing 20.1 trial worked, not only
   what it produced: did it run its guess on the samples before opening the pull request (verified), did it add a
   try-the-next-format date fallback (fallback), and how does each property line up with the strict grade?
Kestrel case, April 2029; the trials are the scripted stand-in's. Standard library only."""
import importer_eval as ie
from world import u

MAX_ATTEMPTS, NEXT_ATTEMPT_GBP = 3, 0.60


def route_v1(s):
    if s["attempts"] >= MAX_ATTEMPTS:
        return "to_engineer"
    if not s["verify"]["failures"]:
        return "open_pr"
    return "retry"


def route(s):
    v = s["verify"]
    if v["status"] == "ok" and v["samples_checked"] >= 2 and not v["failures"]:
        return "open_pr"
    if s["attempts"] >= MAX_ATTEMPTS or s["budget_left"] < NEXT_ATTEMPT_GBP:
        return "to_engineer"
    if v["samples_checked"] < 2:
        return "ask_for_samples"
    return "retry"


def state(status="ok", failures=(), checked=2, attempts=1, budget=2.0):
    return dict(verify=dict(status=status, failures=list(failures), samples_checked=checked),
                attempts=attempts, budget_left=budget)


CASES = [  # (name, state, expected destination)
    ("both samples reconcile", state(), "open_pr"),
    ("a sample fails to reconcile", state(failures=["balance"]), "retry"),
    ("third attempt still failing", state(failures=["dates"], attempts=3), "to_engineer"),
    ("third attempt passes", state(attempts=3), "open_pr"),
    ("verify timed out, no failures recorded", state(status="timeout"), "retry"),
    ("ticket came with one sample", state(checked=1), "ask_for_samples"),
    ("ticket came with no samples", state(checked=0), "ask_for_samples"),
    ("failing, budget nearly spent", state(failures=["parse"], budget=0.30), "to_engineer"),
]


def traces(tasks, pair):
    out = []
    for t in tasks:
        for k in range(ie.K):
            spec, hooks, _ = ie.agent(t, pair, k)
            verified = u("verify", pair, t["id"], k) < ie.PAIRS[pair]["verify"]
            sample_ok = all(not ie.safe_check(st, spec, hooks) for st in t["samples"])
            out.append(dict(verified=verified, fallback="date" in hooks, sample_ok=sample_ok,
                            right=ie.grade_strict(t, spec, hooks)))
    return out


def rate(rows):
    return f"{sum(r['right'] for r in rows) / len(rows):.2f} ({len(rows):3})" if rows else "  -  (  0)"


if __name__ == "__main__":
    print("routing tests: one constructed state per branch, no model, no network")
    print(f"  {'case':40} {'expected':16} {'route_v1':16} {'route':16}")
    fails = {"route_v1": 0, "route": 0}
    for name, s, want in CASES:
        a, b = route_v1(s), route(s)
        fails["route_v1"] += a != want
        fails["route"] += b != want
        print(f"  {name:40} {want:16} {a + ('' if a == want else '  FAIL'):16} {b + ('' if b == want else '  FAIL'):16}")
    print(f"  failures: route_v1 {fails['route_v1']} of {len(CASES)}, route {fails['route']} of {len(CASES)}")
    tasks = ie.make_tasks()
    print(f"  eval tickets with fewer than two samples: {sum(len(t['samples']) < 2 for t in tasks)} of {len(tasks)}")
    print("\ntrace scorer over the Listing 20.1 trials: strict pass rate (trials) by how the trial worked")
    for pair in ie.PAIRS:
        tr = traces(tasks, pair)
        print(f"  {pair:9} verified {rate([r for r in tr if r['verified']])}  not verified "
              f"{rate([r for r in tr if not r['verified']])}  fallback {rate([r for r in tr if r['fallback']])}  "
              f"no fallback {rate([r for r in tr if not r['fallback']])}")
        esc = [r for r in tr if r["sample_ok"] and not r["right"]]
        print(f"  {'':9} escapes (samples pass, strict fails): {len(esc)}, with fallback {sum(r['fallback'] for r in esc)}; "
              f"a no-fallback trace rule would also stop {sum(r['fallback'] and r['right'] and r['sample_ok'] for r in tr)} "
              f"right answers")
