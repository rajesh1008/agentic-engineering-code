"""Listing 18.1: the v0 onboarding chain (May 2028), as it ran on the night of 17 May.

A straight script: each step calls the next. Keys are scoped to the RUN (run-id:line:stmt), the scheme Chapter 7 gave
the rematch command, which protects a resume inside one run and nothing else. There is no checkpoint, so the only
recovery is the runbook's "rerun the chain", which starts again at step 1 with a new run id.
CRASH_AT=rematch:N makes the process SIGKILL itself after the Nth match call returns.
Run: python3 chain.py LEDGER.db RUN_ID"""
import os, sys, signal
from ledger import Ledger
from data import customer

KILL = None
def crash_point(step, i):
    if KILL == (step, i):
        from orch import Killed; raise Killed()
    if os.environ.get("CRASH_AT") == f"{step}:{i}": os.kill(os.getpid(), signal.SIGKILL)

def onboard(ledger, c, run_id):
    cid = c["cid"]
    feed = ledger.create_feed(cid, "live")                                    # 1. the bank feed goes live at once
    ledger.set_csv(cid, False)                                                # 2. CSV upload switched off
    ids = {}
    for l in c["lines"]:                                                      # 3. fourteen months backfilled
        crash_point("backfill", len(ids) + 1)
        ids[l["stmt_id"]] = ledger.post_line(cid, l["stmt_id"], l["amount_p"], key=f"{run_id}:line:{l['stmt_id']}")
    for i, inv in enumerate(c["invoices"], 1):                                # 4. open invoices re-matched
        ledger.match(cid, inv["invoice"], ids[inv["stmt_id"]], key=f"{run_id}:match:{inv['invoice']}")
        crash_point("rematch", i)
    ledger.send_email(cid, "you-are-live")                                    # 5. the customer is told
    return feed

if __name__ == "__main__":
    L = Ledger(sys.argv[1]); onboard(L, customer(), sys.argv[2]); L.close()
