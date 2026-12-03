"""Listing 15.2: the same three tickets, the same scripted 'model', four harnesses. Writes three_tasks_out.json."""
import json
from kloop import Budget, Settings, run_agent
from tasks import TASKS

CONFIGS = [
    Settings("A headless, Nov 2027", budget=None, guard=False, structured=False, verify_contract=False, max_reinjections=None),
    Settings("B + budgets", budget=Budget(), guard=False, structured=False, verify_contract=True),
    Settings("C + repeat guard", budget=Budget(), guard=True, structured=False, verify_contract=True),
    Settings("D + digested output", budget=Budget(), guard=True, structured=True, verify_contract=True),
]

if __name__ == "__main__":
    out = {}
    print(f"{'ticket':26}{'harness':23}{'tools':>6}{'Mtok':>7}{'£':>7}{'min':>7}  result")
    for tname, (Env, Policy, good) in TASKS.items():
        for s in CONFIGS:
            env = Env(); r = run_agent(env, Policy(), s)
            if r["status"] == "killed": ok = "no result left behind"
            elif r["status"] == good and (good != "done" or r["verified"]): ok = "right outcome"
            else: ok = "WRONG outcome" if r["status"] == "done" else "stopped short"
            r["outcome_ok"] = ok
            print(f"{tname:26}{s.name:23}{r['tool_calls']:>6}{r['tokens'] / 1e6:>7.2f}{r['cost']:>7.2f}{r['minutes']:>7.1f}"
                  f"  {r['status']} ({r['reason']}); {ok}")
            out.setdefault(tname, {})[s.name] = r
        print()
    a = out["KES-912 dateutil upgrade"]["A headless, Nov 2027"]
    print(f"KES-912 under A: {a['model_calls']} model calls, {a['compactions']} compactions, {a['reinjections']} 'done' claims sent back by the stop hook")
    json.dump(out, open("three_tasks_out.json", "w"), indent=1)
