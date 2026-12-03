"""Listing 18.7: an orchestrator scorecard (after Johnson, Harness Engineering, Ch 59), by offline replay.

Forty frozen onboarding contracts (fictional customers C2001-C2040, 600 lines each), faults drawn once with a seed
and then held fixed, so both arms see exactly the same world. Arm v0 = the May chain plus the runbook ("rerun it");
arm v1 = the orchestrator (resume, verify, saga, interrupts, freeze rule). Every outcome is measured on the ledger
the run left behind. Crashes here are in-process (orch.Killed) rather than SIGKILL, for speed; Listing 18.3 uses
the real signal. Human minutes and elapsed hours are ASSUMPTIONS, printed below."""
import os, random, sqlite3, json, statistics
import orch, chain
from orch import Run, Killed
from ledger import Ledger
from data import customer
from onboard import ONBOARD_V1, STEPS, COMPS

RATES = {"crash": 0.10, "gap": 0.075, "ambiguous": 0.15, "freeze": 0.05}
MINUTES = {"interrupt": 6, "unwind_duplicates": 240, "unwind_gap": 120, "unpark": 5, "wrong_dates": 300}
HOURS = {"base": 6, "interrupt_wait": 16, "park": 72, "rework": 48, "found_late": 120}
W = "work_scorecard"; os.makedirs(W, exist_ok=True)
for f in os.listdir(W): os.remove(os.path.join(W, f))

rng = random.Random(1859)
CONTRACTS = []
for i in range(40):
    f = {k: rng.random() < p for k, p in RATES.items()}
    CONTRACTS.append({"cid": f"C{2001 + i}", **f, "month_first": f["ambiguous"] and rng.random() < 0.34,
                      "crash_at": ("backfill", rng.randint(50, 590)) if f["crash"] else None})

def escapes(L, c, data, month_first_guess_wrong):
    r = L.report(c["cid"]); out = []
    if r["duplicated_stmt_lines"]: out.append("duplicates")
    elif r["balance_p"] != data["closing_p"]: out.append("balance gap")   # (duplicates break the balance too)
    if month_first_guess_wrong: out.append("wrong month")
    return out, r

def arm_v0(c):
    data = customer(c["cid"], n_lines=600, n_invoices=90)
    if c["gap"]: data = {**data, "lines": data["lines"][3:], "closing_p": data["closing_p"]}
    L = Ledger(f"{W}/v0_{c['cid']}.db"); runs, human, hours, model = 1, 0, HOURS["base"], 2.86
    chain.KILL = c["crash_at"]
    try: chain.onboard(L, data, "run-1")
    except Killed:
        chain.KILL = None; runs += 1; model += 2.86; chain.onboard(L, data, "run-2")   # the runbook: rerun from the top
    chain.KILL = None
    esc, r = escapes(L, c, {**data, "closing_p": customer(c["cid"], 600, 90)["closing_p"]}, c["month_first"])
    human += (MINUTES["unwind_duplicates"] if "duplicates" in esc else 0) + (MINUTES["unwind_gap"] if "balance gap" in esc else 0) \
             + (MINUTES["wrong_dates"] if "wrong month" in esc else 0)
    hours += HOURS["found_late"] if esc else 0
    breach = c["freeze"]                                          # v0 bulk-matches through the month-end freeze
    return dict(esc=esc, runs=runs, human=human, hours=hours, model=model, interrupts=0, audit=(0, L.db.execute(
        "SELECT COUNT(*) FROM keys").fetchone()[0]), breach=breach, deny_ok=not c["freeze"], calls=L.calls)

def run_until_rest(path, ctx, c, tally):
    R = Run(path, ONBOARD_V1, STEPS, COMPS)
    try: st = R.run(ctx)
    except Killed:
        orch.KILL = None; R.db.close(); R = Run(path, ONBOARD_V1, STEPS, COMPS); st = R.run(ctx)   # resume, not a re-run
    if st == "waiting":
        tally["interrupts"] += 1; tally["human"] += MINUTES["interrupt"]; tally["hours"] += HOURS["interrupt_wait"]
        R.resolve("C: customer sent a statement dated on or after the 13th", "Sam"); st = R.run(ctx)
    if st == "parked":
        tally["deny_fired"] = True; tally["human"] += MINUTES["unpark"]; tally["hours"] += HOURS["park"]
        R.put("freeze_lifted", True); R.put("status", "running"); st = R.run(ctx)
    tally["model"] += R.get("gbp", 0); tally["events"].update(
        json.loads(d)["key"] for (d,) in R.db.execute("SELECT data FROM events WHERE type IN ('effect','reconciled')"))
    return st

def arm_v1(c):
    data = customer(c["cid"], n_lines=600, n_invoices=90)
    L = Ledger(f"{W}/v1_{c['cid']}.db")
    t = dict(runs=1, human=0, hours=HOURS["base"], model=0.0, interrupts=0, events=set(), deny_fired=False)
    ctx = {"k": f"{c['cid']}:a1", "ledger": L, "data": data, "gap": c["gap"], "freeze": c["freeze"], "ambiguous": c["ambiguous"]}
    orch.KILL = c["crash_at"]
    st = run_until_rest(f"{W}/v1_{c['cid']}_a1.db", ctx, c, t); orch.KILL = None
    if st == "compensated":                                       # verify caught the gap; history re-requested; attempt 2
        t["runs"] += 1; t["hours"] += HOURS["rework"]
        ctx2 = {**ctx, "k": f"{c['cid']}:a2", "gap": False, "ambiguous": False}
        st = run_until_rest(f"{W}/v1_{c['cid']}_a2.db", ctx2, c, t)
    esc, r = escapes(L, c, data, False)
    keys = [k for (k,) in L.db.execute("SELECT key FROM keys")]
    return dict(esc=esc, runs=t["runs"], human=t["human"], hours=t["hours"], model=t["model"], interrupts=t["interrupts"],
                audit=(sum(k in t["events"] for k in keys), len(keys)), breach=False,
                deny_ok=(t["deny_fired"] == c["freeze"]), calls=L.calls, final=st)

res = {"v0": [arm_v0(c) for c in CONTRACTS], "v1": [arm_v1(c) for c in CONTRACTS]}
print("frozen set: 40 contracts; faults drawn once (seed 1859): " +
      ", ".join(f"{k} {sum(c[k] for c in CONTRACTS)}" for k in RATES) + f", month-first truth {sum(c['month_first'] for c in CONTRACTS)}")
print(f"assumptions: human minutes {MINUTES}\n             elapsed hours {HOURS}; model £2.86 per clean attempt (scripted)\n")
rows = []
def fam(name, unit, f):
    a, b = f(res["v0"]), f(res["v1"]); rows.append((name, unit, a, b))
fam("outcome  escape rate", "onboardings with a defect live / 40", lambda R: sum(bool(x["esc"]) for x in R))
fam("outcome  rework rate", "% re-run from the top or reopened", lambda R: f"{100 * sum(x['runs'] > 1 or bool(x['esc']) for x in R) / 40:.1f}%")
fam("flow     lead time", "median / p90 hours to correct live", lambda R: f"{statistics.median(x['hours'] for x in R):.0f} / {sorted(x['hours'] for x in R)[35]:.0f}")
fam("cost     model", "£ per onboarding (mean)", lambda R: f"£{sum(x['model'] for x in R) / 40:.2f}")
fam("cost     ledger calls", "calls per onboarding (mean)", lambda R: f"{sum(x['calls'] for x in R) / 40:,.0f}")
fam("govern.  audit complete", "ledger effects with a run event", lambda R: f"{100 * sum(x['audit'][0] for x in R) / sum(x['audit'][1] for x in R):.1f}%")
fam("govern.  deny correct", "freeze rule fired iff it applied", lambda R: f"{sum(x['deny_ok'] for x in R)}/40")
fam("human    interrupt rate", "interrupts per onboarding", lambda R: f"{sum(x['interrupts'] for x in R) / 40:.3f}")
fam("human    touch minutes", "per onboarding (mean)", lambda R: f"{sum(x['human'] for x in R) / 40:.1f}")
print(f"{'family / metric':26} {'unit':38} {'v0 chain':>12} {'v1 orch':>12}")
for n, u, a, b in rows: print(f"{n:26} {u:38} {str(a):>12} {str(b):>12}")
kinds = {}
for x in res["v0"]:
    for e in x["esc"]: kinds[e] = kinds.get(e, 0) + 1
print(f"\nv0 escapes by kind: {kinds}; v1 final states: " +
      json.dumps({s: sum(x['final'] == s for x in res['v1']) for s in {x['final'] for x in res['v1']}}))
