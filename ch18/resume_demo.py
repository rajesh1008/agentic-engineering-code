"""Listing 18.3: the same crash under the v1 orchestrator. SIGKILL straight after the 212th match call returns
(before the orchestrator records it), resume in a NEW process, then the runbook's old mistake on purpose:
a fresh run with a new run store from step 1."""
import os, subprocess, sys, json
from ledger import Ledger
from orch import Run
from onboard import ONBOARD_V1, STEPS, COMPS

W = "work_resume"; os.makedirs(W, exist_ok=True)
for f in os.listdir(W): os.remove(os.path.join(W, f))
LDB, RUN1, RUN2 = f"{W}/ledger.db", f"{W}/run-0612.db", f"{W}/run-0613-fresh.db"

def go(run_db, env=None):
    p = subprocess.run([sys.executable, "onboard.py", run_db, LDB, "C1042"], env={**os.environ, **(env or {})},
                       capture_output=True, text=True)
    return p.returncode, p.stdout.strip()

def ledger_line():
    L = Ledger(LDB); r = L.report("C1042"); L.close()
    return (f"feeds live {r['feeds_live']}, csv {r['csv_upload']}, lines {r['active_lines']:,}, duplicated "
            f"{r['duplicated_stmt_lines']}, matches {r['matches_active']}, emails {r['emails_sent']}, "
            f"balance £{r['balance_p']/100:,.2f}")

code, _ = go(RUN1, {"CRASH_AT": "rematch:212"})
R = Run(RUN1, ONBOARD_V1, STEPS, COMPS)
eff = dict(R.db.execute("SELECT status, COUNT(*) FROM effects GROUP BY status").fetchall())
print(f"process 1: exit {code} (SIGKILL) at node {R.get('checkpoint')}; effects {eff}")
print(f"  ledger: {ledger_line()}")
code, out = go(RUN1)
print(f"process 2 (resume): exit {code} {out}")
print(f"  ledger: {ledger_line()}")
for t, node, data in R.db.execute("SELECT type, node, data FROM events WHERE type IN ('resume','reconciled')"):
    print(f"  event {t} at {node} {data if data != '{}' else ''}")
print(f"  run status {R.get('status')}; nodes completed in order: {' > '.join(R.get('completed'))}")
code, out = go(RUN2)
print(f"fresh run from step 1 with a new store: exit {code} {out}")
print(f"  ledger: {ledger_line()}")
