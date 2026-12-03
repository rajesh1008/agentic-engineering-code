"""Listing 25.1: how far ledgerd's Django sits from the supported line, month by month.
usage: python3 drift.py [--json out.json]"""
import json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
REL = json.load(open(f"{HERE}/releases.json"))["series"]
INV = json.load(open(f"{HERE}/inventory.json"))["items"]
ORDER = [s["v"] for s in REL]
# what ledgerd actually ran (Ch5: 3.2 -> 4.2 at the end of 2026; Ch25: the ladder from April 2030)
PINNED = [("2026-12", "4.2"), ("2030-04", "5.0"), ("2030-04", "5.1"), ("2030-05", "5.2"), ("2030-05", "6.0"),
          ("2030-06", "6.1"), ("2030-06", "6.2"), ("2030-07", "2028"), ("2030-07", "2029")]

def months(a, b):
    y, m = map(int, a.split("-"))
    while f"{y:04d}-{m:02d}" <= b:
        yield f"{y:04d}-{m:02d}"; m += 1
        if m == 13: y, m = y + 1, 1

def gap(a, b):  # whole months from a to b
    ya, ma = map(int, a.split("-")); yb, mb = map(int, b.split("-")); return (yb - ya) * 12 + (mb - ma)

def pinned_at(month):
    v = "3.2"
    for when, ver in PINNED:
        if when <= month: v = ver
    return v

def state(month):
    v = pinned_at(month); s = next(r for r in REL if r["v"] == v)
    newer = [r for r in REL if ORDER.index(r["v"]) > ORDER.index(v) and r["released"] <= month]
    unsupported = max(0, gap(s["support_ends"], month)) if s["support_ends"] <= month else 0
    pending = [i for i in INV if ORDER.index(i["removed_in"]) > ORDER.index(v) and any(r["v"] == i["removed_in"] for r in newer)]
    return {"month": month, "pinned": v, "behind": len(newer), "months_unsupported": unsupported,
            "removal_items": len(pending), "removal_sites": sum(i["sites"] for i in pending),
            "latest": newer[-1]["v"] if newer else v}

if __name__ == "__main__":
    rows = [state(m) for m in months("2027-01", "2030-08")]
    print("month    pinned  latest  releases_behind  months_unsupported  removals_waiting (items/sites)")
    for r in rows:
        if r["month"][5:] in ("01", "07") or r["month"] in ("2026-12", "2030-04", "2030-05", "2030-06"):
            print(f"{r['month']}  {r['pinned']:>6}  {r['latest']:>6}  {r['behind']:>15}  {r['months_unsupported']:>18}  {r['removal_items']:>6} / {r['removal_sites']}")
    a = next(r for r in rows if r["month"] == "2030-03")
    print(f"\nMarch 2030: Django {a['pinned']}, out of support for {a['months_unsupported']} months, {a['behind']} feature releases behind;")
    print(f"  {a['removal_items']} deprecated APIs in use have been removed upstream since, at {a['removal_sites']} call sites.")
    if "--json" in sys.argv: json.dump(rows, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
