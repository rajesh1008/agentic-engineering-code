"""Listing 25.11: three upgrade policies for ledgerd's Django, January 2027 to July 2030.

Release and support dates come from releases.json (Django's download page and roadmap); the call sites per
removal come from the illustrative inventory. Each policy climbs one feature release per change (a rung).
usage: python3 cadence.py
"""
import json, os, collections
from ladder import INV
HERE = os.path.dirname(os.path.abspath(__file__))
SERIES = json.load(open(f"{HERE}/releases.json"))["series"]
ORDER = [s["v"] for s in SERIES]
REL = {s["v"]: s["released"] for s in SERIES}
END = {s["v"]: s["support_ends"] for s in SERIES}
SITES = collections.Counter(); [SITES.update({i["removed_in"]: i["sites"]}) for i in INV]

def months(a, b):
    """Months from a to b, both 'YYYY-MM'."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:]) - int(a[5:])

def add(m, k):
    y, mo = divmod(int(m[:4]) * 12 + int(m[5:]) - 1 + k, 12); return f"{y:04d}-{mo + 1:02d}"

def newest(m, lag):
    return max((v for v in ORDER if months(REL[v], m) >= lag), key=ORDER.index)

CASE = {"5.0": "2030-04", "5.1": "2030-04", "5.2": "2030-05", "6.0": "2030-05", "6.1": "2030-05",
        "6.2": "2030-06", "2028": "2030-07", "2029": "2030-07"}       # the rungs as they merged in this chapter

def quarter(m):
    return f"{m[:4]}Q{(int(m[5:]) - 1) // 3 + 1}"

def run(policy, start="2027-01", stop="2030-07", current="4.2"):
    m, rungs, unsupported = start, [], 0
    while months(m, stop) >= 0:
        if policy == "what happened":
            due = [v for v in ORDER if CASE.get(v) == m]
        else:
            go = policy == "track each release" or months(m, END[current]) <= 6
            target = newest(m, lag=2) if go else current
            due = ORDER[ORDER.index(current) + 1: ORDER.index(target) + 1]
        for v in due:
            rungs.append((m, v)); current = v
        if months(m, END[current]) <= 0: unsupported += 1
        m = add(m, 1)
    return rungs, unsupported, current

if __name__ == "__main__":
    print("Start: January 2027, on 4.2 (out of security support since April 2026). One rung per feature release.\n")
    for p in ("track each release", "move 6 months before support ends", "what happened"):
        rungs, uns, cur = run(p)
        per_q = collections.Counter()
        for m, v in rungs: per_q[quarter(m)] += SITES[v]
        print(p)
        print(f"  rungs {len(rungs)} in {len(per_q)} quarters; months out of security support {uns} of 43; on {cur} in July 2030")
        print("  call sites changed per quarter: " + ", ".join(f"{q} {n}" for q, n in sorted(per_q.items())))
        print("  " + ", ".join(f"{v}@{m}" for m, v in rungs) + "\n")
