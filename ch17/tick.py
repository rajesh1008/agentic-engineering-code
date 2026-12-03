"""Listing 17.5: kbg's sixty-second tick, after Johnson's reconciler (Harness Engineering, Ch 49).

derive() is pure: snapshot in, actions out, no I/O. dispatch() is the only part with side effects, and it refuses
an action whose dedup key (item + phase + hash of what the derivation saw) is already in flight.
Run: python3 tick.py"""
import hashlib, json

SNAPSHOT = {   # what one tick reads: work/KES-1204/feature_list.json + open PRs + the task's budget and caps
  "at": "2028-04-25T09:01:00+01:00", "task": "KES-1204", "max_open_prs": 3, "max_in_flight": 3, "paused": False,
  "budget": {"cap": 150.00, "spent": 61.20},
  "items": [
    {"name": "vat_summary",          "passes": True,  "attempts": 1, "pr": {"number": 7, "state": "merged"}},
    {"name": "credit_note_register", "passes": True,  "attempts": 1, "pr": {"number": 8, "state": "open", "ci": "green", "approvals": 2}},
    {"name": "daily_cash",           "passes": True,  "attempts": 2, "pr": {"number": 9, "state": "open", "ci": "green", "approvals": 0}},
    {"name": "ar_ageing",            "passes": False, "attempts": 3, "pr": None},
    {"name": "bank_charges_7820",    "passes": False, "attempts": 0, "pr": None, "in_flight": "kbg-0412"},
    {"name": "tds_deductions",       "passes": False, "attempts": 1, "pr": None},
    {"name": "report_42",            "passes": False, "attempts": 0, "pr": None},
    {"name": "report_57",            "passes": False, "attempts": 0, "pr": None},
  ]}

def derive(s):
    """Same snapshot, same actions. Order matters: finish work before starting work."""
    if s["paused"]: return [("*", "no_action", "label kbg:paused")]
    if s["budget"]["spent"] >= 0.8 * s["budget"]["cap"]: return [("*", "alert", "80% of task budget spent")]
    acts = []; open_prs = sum(1 for i in s["items"] if i["pr"] and i["pr"]["state"] == "open")
    in_flight = sum(1 for i in s["items"] if i.get("in_flight"))
    for i in s["items"]:
        n, pr = i["name"], i["pr"]
        if pr and pr["state"] == "merged": acts.append((n, "close", "mark done in PROGRESS.md"))
        elif pr and pr["state"] == "open" and pr["ci"] == "green" and pr["approvals"] >= 2: acts.append((n, "merge", "queue for merge gate"))
        elif pr and pr["state"] == "open": acts.append((n, "no_action", "waiting on review"))
        elif i["attempts"] >= 3: acts.append((n, "dead_letter", "3 attempts; Tom and Rahul read it Monday"))
        elif i.get("in_flight"): acts.append((n, "no_action", f"in flight as {i['in_flight']}"))
        elif open_prs >= s["max_open_prs"]: acts.append((n, "no_action", "backpressure: open-PR cap reached"))
        elif in_flight >= s["max_in_flight"]: acts.append((n, "no_action", "3 sessions already running"))
        else: acts.append((n, "dispatch", "fresh worktree, one report, bounded session")); in_flight += 1
    return acts

def key(s, item, phase):
    seen = json.dumps([i for i in s["items"] if i["name"] == item], sort_keys=True)
    return f"{s['task']}:{item}:{phase}:{hashlib.sha256(seen.encode()).hexdigest()[:4]}"

def dispatch(s, acts, locks):
    for item, action, why in acts:
        if action != "dispatch": continue
        k = key(s, item, "implementation")
        if k in locks: print(f"  refused  {item:22} dedup key {k} already in flight"); continue
        locks.add(k); print(f"  launched {item:22} key {k}")

if __name__ == "__main__":
    a1, a2 = derive(SNAPSHOT), derive(json.loads(json.dumps(SNAPSHOT)))
    print(f"tick at {SNAPSHOT['at']}: {len(a1)} derivations, replay identical: {a1 == a2}")
    for item, action, why in a1: print(f"  {item:22} {action:12} {why}")
    locks = set()
    print("dispatch, first tick:"); dispatch(SNAPSHOT, a1, locks)
    print("dispatch, same snapshot again (a webhook retry, a second daemon, a restart):"); dispatch(SNAPSHOT, a2, locks)
