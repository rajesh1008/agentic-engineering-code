"""The v1 onboarding workflow (June 2028) as data, its steps, and its compensations.

Scripted model (deterministic): detect_format is one model call; build_importer is an agent step whose first
attempt gets Northgate Bank's sign convention wrong and whose second gets it right. Prices are assumptions.
Run: python3 onboard.py RUN.db LEDGER.db CID [gap] [freeze] [ambiguous]      (flags inject the saga faults)
     python3 onboard.py RUN.db LEDGER.db CID resolve CHOICE BY               (answer an interrupt, then resume)"""
import sys, json
from orch import Run, Interrupt, StepFailed
from ledger import Ledger
from data import customer

N = lambda kind, **kw: {"kind": kind, **kw}
ONBOARD_V1 = {"name": "onboard-v1", "start": "intake", "end": "end", "nodes": {
    "intake": N("fixed"), "detect_format": N("model"),
    "build_importer": N("agent", loop={"bound": 3, "exit": "escalate"}), "reconcile": N("fixed"),
    "expand_feed": N("fixed", compensate="disable_feed"), "backfill": N("fixed", compensate="reverse_lines"),
    "verify": N("fixed"), "switch": N("fixed", pivot=True), "rematch": N("fixed", retry=3),
    "notify_live": N("fixed", retry=3), "escalate": N("fixed"), "end": N("fixed")},
  "edges": [("intake", "detect_format", None), ("detect_format", "build_importer", None),
    ("build_importer", "reconcile", None),
    ("reconcile", "expand_feed", "passed"), ("reconcile", "build_importer", "retry"),   # the one back edge
    ("reconcile", "escalate", "exhausted"),                                            # its exit hatch
    ("expand_feed", "backfill", None), ("backfill", "verify", None), ("verify", "switch", None),
    ("switch", "rematch", None), ("rematch", "notify_live", None), ("notify_live", "end", None),
    ("escalate", "end", None)]}

PRICE = {"model": 0.06, "agent_attempt": 1.40}     # GBP per call / per attempt: assumptions

def intake(r, c):
    return {"lines": len(c["data"]["lines"]), "invoices": len(c["data"]["invoices"])}

def detect_format(r, c):
    r.put("gbp", r.get("gbp", 0) + PRICE["model"])
    if c["ambiguous"]:
        choice = r.get("resolution")
        if choice is None:
            raise Interrupt("Sample dates are all <= 12 in both positions (e.g. 03/04/2028). Day-first or month-first?",
                ["A: day-first (dd/mm/yyyy), as every UK bank format so far", "B: month-first (mm/dd/yyyy)",
                 "C: ask the customer for one statement from the 13th or later"],
                "C, because A is likely but a wrong guess posts every line in the wrong month",
                "every backfilled line dated in the wrong month; 14 months of reversals; customer statements wrong",
                {"node": "detect_format", "samples": 3})
        return {"date_format": {"A": "%d/%m/%Y", "B": "%m/%d/%Y", "C": "%d/%m/%Y"}[choice[0]], "decided_by": "person"}
    return {"date_format": "%d/%m/%Y", "decided_by": "model"}

def build_importer(r, c):
    attempt = r.get("loops", {}).get("build_importer", 1)
    r.put("gbp", r.get("gbp", 0) + PRICE["agent_attempt"])
    r.put("importer", {"sign": "dr_column" if attempt >= 2 else "as_exported", "attempt": attempt})
    return {"attempt": attempt}

def reconcile(r, c):
    imp = r.get("importer"); lines = c["data"]["lines"][:300]                  # three sample statements
    parsed = sum(l["amount_p"] if imp["sign"] == "dr_column" else abs(l["amount_p"]) for l in lines)
    expected = sum(l["amount_p"] for l in lines)
    return {"passed": parsed == expected, "diff_p": parsed - expected}

def expand_feed(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]; key = f"{k}:feed"
    r.put("feed", r.effect("expand_feed", key, lambda: L.create_feed(cid, "shadow", key=key), L.get_by_key))

def backfill(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    lines = c["data"]["lines"][3:] if c["gap"] else c["data"]["lines"]          # gap: the feed's history starts a day late
    for l in lines:
        key = f"{k}:line:{l['stmt_id']}"            # a BUSINESS key: customer, onboarding attempt, statement line
        r.effect("backfill", key, lambda l=l, key=key: L.post_line(cid, l["stmt_id"], l["amount_p"], key=key), L.get_by_key)

def verify(r, c):
    rep = c["ledger"].report(c["data"]["cid"])
    gap = c["data"]["closing_p"] - rep["balance_p"]
    if gap or rep["duplicated_stmt_lines"]:
        raise StepFailed(f"ledger £{rep['balance_p']/100:,.2f} vs last CSV statement £{c['data']['closing_p']/100:,.2f}"
                         f" (gap £{gap/100:,.2f}); duplicates {rep['duplicated_stmt_lines']}")
    return {"passed": True}

def switch(r, c):                                                                # the pivot
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    r.effect("switch", f"{k}:feed:live", lambda: L.set_feed(r.get("feed"), "live", key=f"{k}:feed:live"), L.get_by_key)
    r.effect("switch", f"{k}:csv:off", lambda: L.set_csv(cid, False, key=f"{k}:csv:off"), L.get_by_key)
    r.effect("switch", f"{k}:email:cutover", lambda: L.send_email(cid, "cutover", key=f"{k}:email:cutover"), L.get_by_key)

def rematch(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    if c["freeze"] and not r.get("freeze_lifted"):
        raise StepFailed("month-end freeze: no bulk matching in the last two working days")
    for inv in c["data"]["invoices"]:
        key = f"{k}:match:{inv['invoice']}"
        line = L.get_by_key(f"{k}:line:{inv['stmt_id']}")
        r.effect("rematch", key, lambda inv=inv, line=line, key=key: L.match(cid, inv["invoice"], line, key=key), L.get_by_key)

def notify_live(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    r.effect("notify_live", f"{k}:email:live", lambda: L.send_email(cid, "you-are-live", key=f"{k}:email:live"), L.get_by_key)

def escalate(r, c):
    raise Interrupt("The importer did not reconcile in 3 attempts.", ["A: take over the importer", "B: stop this onboarding"],
                    "A", "a wrong importer posts wrong lines", {"node": "escalate"})

def disable_feed(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    r.effect("comp:feed", f"{k}:feed:disable", lambda: L.set_feed(r.get("feed"), "disabled", key=f"{k}:feed:disable"), L.get_by_key)

def reverse_lines(r, c):
    L, cid, k = c["ledger"], c["data"]["cid"], c["k"]
    posted = [k for (k,) in r.db.execute("SELECT key FROM effects WHERE node='backfill' AND status='committed'")]
    for key in posted:
        line_id = L.get_by_key(key); rkey = key.replace(":line:", ":rev:")
        r.effect("comp:backfill", rkey, lambda line_id=line_id, rkey=rkey: L.reverse_line(line_id, key=rkey), L.get_by_key)

STEPS = {k: v for k, v in globals().items() if k in ONBOARD_V1["nodes"]}
COMPS = {"disable_feed": disable_feed, "reverse_lines": reverse_lines}

def main(argv):
    run_db, ledger_db, cid, *flags = argv
    data = customer(cid) if cid == "C1042" else customer(cid, n_lines=600, n_invoices=90)
    L = Ledger(ledger_db); R = Run(run_db, ONBOARD_V1, STEPS, COMPS)
    if flags[:1] == ["resolve"]:
        R.resolve(flags[1], flags[2]); flags = json.loads(R.get("flags", "[]"))
    elif not R.get("flags"): R.put("flags", json.dumps(flags))
    else: flags = json.loads(R.get("flags"))
    if "lift" in argv: R.put("freeze_lifted", True); R.put("status", "running"); R.put("dead_letter", None); R.event("unparked", R.get("checkpoint"), by=argv[-1])
    attempt = next((f.split("=")[1] for f in flags if f.startswith("attempt=")), "1")
    ctx = {"k": f"{cid}:a{attempt}", "ledger": L, "data": data, "gap": "gap" in flags, "freeze": "freeze" in flags, "ambiguous": "ambiguous" in flags}
    status = R.run(ctx)
    print(json.dumps({"status": status, **R.stats, "gbp_model": round(R.get("gbp", 0), 2)}))
    L.close()

if __name__ == "__main__":
    main(sys.argv[1:])
