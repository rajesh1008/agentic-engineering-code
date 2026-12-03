"""Drives Listing 18.1: the crash at 01:52 and the runbook rerun the next morning."""
import os, subprocess, sys
from ledger import Ledger

DB = "work_chain/ledger.db"
os.makedirs("work_chain", exist_ok=True)
for f in os.listdir("work_chain"): os.remove(os.path.join("work_chain", f))

def show(label):
    L = Ledger(DB); r = L.report("C1042"); L.close()
    print(f"{label}")
    r["balance"] = f"£{r.pop('balance_p') / 100:,.2f}"
    for k, v in r.items(): print(f"    {k:24} {v:,}" if isinstance(v, int) else f"    {k:24} {v}")

r = subprocess.run([sys.executable, "chain.py", DB, "run-0517-2330"], env={**os.environ, "CRASH_AT": "rematch:212"})
print(f"run-0517-2330 exit {r.returncode} ({'SIGKILL' if r.returncode == -9 else 'ok'}) during step 4, rematch")
show("ledger for C1042 after the crash (what Thursday morning found):")
r = subprocess.run([sys.executable, "chain.py", DB, "run-0518-0915"])
print(f"\nrunbook rerun run-0518-0915 exit {r.returncode}")
show("ledger for C1042 after the rerun:")
