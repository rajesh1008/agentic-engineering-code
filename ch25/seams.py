"""Listing 25.7: how much of the climb a seam would have made local (Ford's locality, Parnas's information hiding).

Groups the removals in inventory.json by the decision they belong to, then asks: if every use of that
decision had gone through one Kestrel module (a seam), how would Ford's classification of the climb change?
The grouping and the choice of what a seam could hide are illustrative judgements, marked below.
usage: python3 seams.py
"""
import collections
from ladder import INV, classify

# decision -> removals that follow from it (illustrative grouping)
DECISIONS = {
    "which time-zone library":   ["tz-utc", "pytz", "is-dst"],
    "how links are signed":      ["signer-args", "hmac-sha256"],
    "how mail is sent":          ["mail-kwargs"],
    "how JSON responses are built": ["json-safe"],
    "test assertion helpers":    ["queryset-equal"],
    "compatibility imports":     ["cached-property", "middleware-mixin"],
}
SEAMLESS = "no seam (models, ORM, forms)"

def quadrants(items):
    q, s = collections.Counter(), collections.Counter()
    for i in items:
        n = classify(i)[2]; q[n] += 1; s[n] += i["sites"]
    return q, s

if __name__ == "__main__":
    by_id = {i["id"]: i for i in INV}
    seamed = set(x for v in DECISIONS.values() for x in v)
    print(f"{'decision':<30} removals  sites  modules today  with a seam")
    for d, ids in DECISIONS.items():
        its = [by_id[x] for x in ids]
        mods = max(i["modules"] for i in its)
        print(f"{d:<30} {len(its):>8} {sum(i['sites'] for i in its):>6} {mods:>14} {1:>12}")
    rest = [i for i in INV if i["id"] not in seamed]
    print(f"{SEAMLESS:<30} {len(rest):>8} {sum(i['sites'] for i in rest):>6} {'(unchanged)':>14}")

    after = [dict(i, modules=1) if i["id"] in seamed else i for i in INV]
    (qb, sb), (qa, sa) = quadrants(INV), quadrants(after)
    print(f"\n{'Ford quadrant (items)':<22} {'as built':>9} {'with seams':>11}")
    for n in ("revision", "transformation", "rewriting", "translation"):
        print(f"{n:<22} {qb[n]:>9} {qa[n]:>11}")
    dist_b = sum(1 for i in INV if classify(i)[0] == "distributed")
    dist_a = sum(1 for i in after if classify(i)[0] == "distributed")
    mods_b = sum(i["modules"] for i in INV); mods_a = sum(i["modules"] for i in after)
    print(f"\ndistributed removals: {dist_b} -> {dist_a}; module edits across the climb: {mods_b} -> {mods_a}")
    interp = [i for i in after if classify(i)[1] == "interpretive" and classify(i)[0] == "distributed"]
    print("still distributed and interpretive:", ", ".join(i["id"] for i in interp) or "none")
