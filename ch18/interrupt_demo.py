"""Listing 18.6: an interrupt is a durable object, not a held-open process.
Process 1 stops at detect_format with a five-field interrupt and exits. Process 2, started after a person has
answered, records the resolution and resumes from the checkpoint. C1057 is a fictional customer (600 lines)."""
import os, subprocess, sys, json
from orch import Run
from onboard import ONBOARD_V1, STEPS, COMPS

W = "work_interrupt"; os.makedirs(W, exist_ok=True)
for f in os.listdir(W): os.remove(os.path.join(W, f))
args = [sys.executable, "onboard.py", f"{W}/run.db", f"{W}/ledger.db", "C1057"]
p = subprocess.run(args + ["ambiguous"], capture_output=True, text=True)
print(f"process 1 (pid gone after exit): {p.stdout.strip()}")
R = Run(f"{W}/run.db", ONBOARD_V1, STEPS, COMPS)
print("interrupt record, as filed on the onboarding ticket:")
for k, v in R.get("interrupt").items(): print(f"    {k:20} {v}")
p = subprocess.run(args + ["resolve", "C: customer sent a statement dated 14/03/2028; day-first confirmed", "Sam"],
                   capture_output=True, text=True)
print(f"process 2 (after Sam's answer): {p.stdout.strip()}")
print(f"    resolution: {R.get('interrupt')['resolution']}")
print("    events: " + ", ".join(f"{t} {n}" for t, n in R.db.execute(
      "SELECT type,node FROM events WHERE type IN ('start','interrupt','resolved','resume','finished')")))
out = json.loads(R.db.execute("SELECT data FROM events WHERE type='node_done' AND node='detect_format'").fetchone()[0])
print(f"    detect_format output: {out['out']}")
