"""Listing 15.4: Kestrel's statement import as a DAG (function composition), with failure drawn as edges.
Stages never choose the next stage. The only back-edge is a bounded retry for transient failures, and it lives
inside the stage wrapper, not in the topology. Statements and failures are synthetic. Run: python3 dag_or_loop.py"""
from functools import reduce

class Transient(Exception): pass      # bank API timeout, rate limit: worth a bounded retry
class Permanent(Exception): pass      # malformed file: retrying will never help; route to dead letter
class Tolerable(Exception): pass      # optional enrichment missing: carry on, set a flag

def parse(st):
    if st["shape"] == "malformed": raise Permanent("MT940 :61: line has no amount")
    return {**st, "lines": st["n"]}
def fetch_remittances(st):                                      # calls the bank sandbox; may time out
    if st["shape"] == "slow_bank" and st["attempt"] < 2: raise Transient("bank API timeout after 30 s")
    if st["shape"] == "no_remit": raise Tolerable("no remittance file for this statement")
    return {**st, "remits": st["n"] // 3}
def classify_charges(st):                                       # the model works INSIDE this node
    return {**st, "charges": sum(1 for i in range(st["n"]) if i % 17 == 0)}
def match(st):
    return {**st, "matched": st["n"] - st["charges"] - (1 if st.get("flags") else 0)}

PIPELINE = [parse, fetch_remittances, classify_charges, match]     # the authored order: charter, written as a list
MAX_RETRIES = 2

def guarded(stage):
    """Failure is an edge. Transient -> bounded retry (a small loop). Tolerable -> forward with a flag.
    Permanent -> dead letter. Nothing raises into the void."""
    def run(st):
        if st.get("dead"): return st
        for attempt in range(MAX_RETRIES + 1):
            try:
                return stage({**st, "attempt": attempt})
            except Transient as e:
                st = {**st, "retries": st.get("retries", 0) + 1, "last_error": str(e)}
            except Tolerable as e:
                return {**st, "flags": st.get("flags", []) + [f"{stage.__name__}: {e}"]}
            except Permanent as e:
                return {**st, "dead": f"{stage.__name__}: {e}"}
        return {**st, "dead": f"{stage.__name__}: gave up after {MAX_RETRIES + 1} attempts ({st['last_error']})"}
    return run

def run_one(st): return reduce(lambda acc, stage: guarded(stage)(acc), PIPELINE, st)

STATEMENTS = [{"id": f"ST-{4100 + i}", "n": 40 + 7 * i, "shape": s} for i, s in enumerate(
    ["ok", "ok", "slow_bank", "ok", "malformed", "no_remit", "ok", "slow_bank", "ok", "ok", "no_remit", "ok"])]

if __name__ == "__main__":
    results = list(map(run_one, STATEMENTS))              # independent items: map, not a loop over shared state
    for r in results:
        if r.get("dead"): print(f"{r['id']}  dead-letter   {r['dead']}")
        elif r.get("flags"): print(f"{r['id']}  matched {r['matched']:>3}  flagged: {r['flags'][0]}")
        elif r.get("retries"): print(f"{r['id']}  matched {r['matched']:>3}  after {r['retries']} retries")
    clean = sum(1 for r in results if not r.get("dead") and not r.get("flags") and not r.get("retries"))
    print(f"{len(results)} statements: {clean} clean, {sum(1 for r in results if r.get('retries') and not r.get('dead'))} retried, "
          f"{sum(1 for r in results if r.get('flags'))} flagged, {sum(1 for r in results if r.get('dead'))} dead-lettered; "
          f"model calls inside classify_charges: {sum(1 for r in results if not r.get('dead'))}")
