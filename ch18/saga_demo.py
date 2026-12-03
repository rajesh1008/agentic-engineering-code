"""Listing 18.4: the saga. Four runs for customer C1042, each on a fresh ledger and run store.
  A  verify fails (the feed's history starts a day late): compensate in reverse
  B  as A, and the ledger returns 503 twice during the reversals: bounded retry inside the compensation
  C  as A, and the ledger refuses to disable the feed: the compensation cannot finish -> stuck, dead letter
  D  rematch fails AFTER the pivot (month-end freeze): no compensation, park, then resume forward"""
import os, subprocess, sys, json
from ledger import Ledger
from orch import Run
from onboard import ONBOARD_V1, STEPS, COMPS

def scenario(tag, flags, faults=""):
    W = f"work_saga_{tag}"; os.makedirs(W, exist_ok=True)
    for f in os.listdir(W): os.remove(os.path.join(W, f))
    env = {**os.environ, "LEDGER_FAULTS": faults}
    p = subprocess.run([sys.executable, "onboard.py", f"{W}/run.db", f"{W}/ledger.db", "C1042", *flags],
                       env=env, capture_output=True, text=True)
    return W, json.loads(p.stdout)

def explain(W):
    R = Run(f"{W}/run.db", ONBOARD_V1, STEPS, COMPS)
    for t, node, data in R.db.execute("SELECT type,node,data FROM events WHERE type IN "
                                      "('failed','transient','compensated','stuck','parked','saga_compensated','unparked','finished')"):
        d = json.loads(data); print(f"    {t:16} {node:12} {d.get('error') or d.get('by') or ''}")
    if R.get("dead_letter"): print(f"    dead letter: {R.get('dead_letter')}")
    L = Ledger(f"{W}/ledger.db"); r = L.report("C1042"); L.close()
    print(f"    ledger: feeds live {r['feeds_live']} shadow {r['feeds_shadow']} disabled {r['feeds_disabled']}; "
          f"csv {r['csv_upload']}; rows {r['rows_in_lines_table']:,}, active lines {r['active_lines']:,}; "
          f"balance £{r['balance_p']/100:,.2f}; matches {r['matches_active']}; emails {r['emails_sent']}")

for tag, flags, faults, label in [("A", ["gap"], "", "verify fails before the pivot"),
                                  ("B", ["gap"], "reverse_line:2", "verify fails, ledger 503 twice while undoing"),
                                  ("C", ["gap"], "disable_feed:refuse", "verify fails, ledger refuses to disable the feed"),
                                  ("D", ["freeze"], "", "rematch fails after the pivot")]:
    W, out = scenario(tag, flags, faults)
    print(f"{tag}: {label} -> status {out['status']}")
    explain(W)
    if out["status"] == "parked":
        p = subprocess.run([sys.executable, "onboard.py", f"{W}/run.db", f"{W}/ledger.db", "C1042", "lift", "Priyanka"],
                           capture_output=True, text=True)
        print(f"  {tag}: freeze lifted on 3 July, resumed forward -> {json.loads(p.stdout)['status']}")
        explain(W)
