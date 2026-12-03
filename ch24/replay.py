"""Record the legacy engine's decisions on the archive (golden master) and replay a candidate against them.
usage: python3 replay.py record | jan | spec | spec-fullcal"""
import sys, os, json, collections
import corpus, harness, perline_jan, spec_engine

HERE = os.path.dirname(os.path.abspath(__file__))
GOLD = os.path.join(HERE, "work_golden", "golden.jsonl")
SAMPLE = ("2030-01-01", "2030-02-28")       # the window Divya tested in January

def cause(g, c):
    if g["reason"] == "payer-day group" or c["reason"] == "payer-day group":
        return "payer-day group"
    if "habit" in g["reason"] or (g["reason"] != "unknown payer" and c["reason"] == "unknown payer"):
        return "habits table"
    if "year-end" in g["reason"] or "year-end" in c["reason"]:
        return "year-end hold"
    if c["reason"].startswith("reference") and not g["reason"].startswith("reference"):
        return "18-character reference"
    if {g["reason"], c["reason"]} <= {"amount and date", "no candidate", "ambiguous"}:
        return "holiday calendar"
    return "other: " + g["reason"] + " -> " + c["reason"]

def load_gold(cases):
    if not os.path.exists(GOLD):
        os.makedirs(os.path.dirname(GOLD), exist_ok=True)
        harness.record(cases, GOLD)
    with open(GOLD) as f:
        return [json.loads(x) for x in f]

def replay(cases, gold, candidate):
    rows = []
    for case, g in zip(cases, gold):
        assert harness.case_key(case) == g["key"], "archive changed since recording"
        got = {d["line"]: d for d in candidate(case)}
        for d in g["decisions"]:
            c = got[d["line"]]
            same = (d["action"], d["invoices"]) == (c["action"], c["invoices"])
            rows.append((case["statement"]["date"], same, None if same else cause(d, c)))
    return rows

def report(name, rows):
    print(f"candidate: {name}")
    for label, lo, hi in [("Jan-Feb 2030 sample", *SAMPLE), ("full archive Mar 2027-Feb 2030", "0", "9")]:
        sel = [r for r in rows if lo <= r[0] <= hi]
        bad = [r for r in sel if not r[1]]
        print(f"  {label:32s} {len(sel):5d} lines  {len(bad):4d} differ ({100*len(bad)/len(sel):.1f}%)")
        for k, v in collections.Counter(r[2] for r in bad).most_common():
            print(f"      {v:4d}  {k}")

if __name__ == "__main__":
    cases = corpus.build()
    arg = sys.argv[1] if len(sys.argv) > 1 else "jan"
    if arg == "record":
        if os.path.exists(GOLD):
            os.remove(GOLD)
        gold = load_gold(cases)
        print(f"recorded {len(gold)} statements, {sum(len(g['decisions']) for g in gold)} line decisions -> work_golden/golden.jsonl")
        sys.exit()
    gold = load_gold(cases)
    spec = spec_engine.load()
    if arg == "jan":
        report("perline_jan.py (January prototype)", replay(cases, gold, perline_jan.run))
    elif arg == "spec":
        report("spec_engine.py with spec.json as recovered", replay(cases, gold, lambda c: spec_engine.match_statement(c, spec)))
    elif arg == "spec-fullcal":
        spec["amount_only"]["calendar"] = "full"
        report("spec_engine.py, calendar = full (the intended change)", replay(cases, gold, lambda c: spec_engine.match_statement(c, spec)))
