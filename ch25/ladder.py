"""Listing 25.2: classify every removal ledgerd must absorb (Ford's two axes), then compare one jump with a ladder.
usage: python3 ladder.py [--json out.json]"""
import json, sys, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
INV = json.load(open(f"{HERE}/inventory.json"))["items"]
ORDER = [s["v"] for s in json.load(open(f"{HERE}/releases.json"))["series"]]
START, TARGET = "4.2", "2029"
HOPS = ORDER[ORDER.index(START) + 1: ORDER.index(TARGET) + 1]
OWN_CODEMOD = {"cached-property", "middleware-mixin"}   # pure import-path renames with no django-upgrade fixer

def classify(i):
    where = "local" if i["modules"] <= 2 else "distributed"
    how = "mechanical" if (i["fixer"] or i["id"] in OWN_CODEMOD) else "interpretive"
    name = {("local", "mechanical"): "revision", ("distributed", "mechanical"): "transformation",
            ("local", "interpretive"): "rewriting", ("distributed", "interpretive"): "translation"}[(where, how)]
    tool = (f"django-upgrade fixer {i['fixer']}" if i["fixer"] else "own codemod" if i["id"] in OWN_CODEMOD
            else "agent task + replay" if i["kind"] != "behaviour" else "agent task + backtest + decision")
    return where, how, name, tool

def warned_at(removed):  # deprecation policy: warnings for at least two feature releases before removal
    k = ORDER.index(removed); return ORDER[max(ORDER.index(START), k - 2)]

if __name__ == "__main__":
    print(f"{len(INV)} removals between Django {START} and {TARGET}, {sum(i['sites'] for i in INV)} call sites\n")
    quad = collections.Counter(); qsites = collections.Counter(); per_hop = {h: [] for h in HOPS}
    for i in INV:
        w, h, n, t = classify(i); quad[n] += 1; qsites[n] += i["sites"]; per_hop[i["removed_in"]].append((i, n, t))
    for n in ("revision", "transformation", "rewriting", "translation"):
        print(f"  {n:<15} {quad[n]:>2} items {qsites[n]:>4} sites")
    print("\nLADDER (one feature release per pull request)")
    out = []
    for h in HOPS:
        items = per_hop[h]
        mech = sum(i["sites"] for i, n, t in items if n in ("revision", "transformation"))
        interp = [(i, n, t) for i, n, t in items if n in ("rewriting", "translation")]
        beh = [i["id"] for i, n, t in items if i["kind"] == "behaviour"]
        print(f"  -> {h:<5} {len(items):>2} removals  mechanical sites {mech:>3}  interpretive items {len(interp)}"
              + (f"  silent behaviour: {', '.join(beh)}" if beh else ""))
        for i, n, t in items:
            print(f"       {i['id']:<17} {n:<15} {i['sites']:>3} sites  {t}" + (f"  (warns from {warned_at(i['removed_in'])})" if i["kind"] != "behaviour" else ""))
        out.append({"hop": h, "mech": mech, "interp_sites": sum(i["sites"] for i, n, t in interp), "behaviour": len(beh), "items": len(items)})
    allb = [i["id"] for i in INV if i["kind"] == "behaviour"]
    print("\nONE JUMP (4.2 straight to 2029, what the dependency loop tried)")
    print(f"  one pull request: {len(INV)} removals, {sum(i['sites'] for i in INV)} sites, {len(allb)} silent behaviour changes mixed in")
    warnable = [i for i in INV if i["kind"] != "behaviour"]
    unseen = [i for i in warnable if warned_at(i["removed_in"]) != START]
    print(f"  {len(unseen)} of {len(warnable)} removals only warn in releases the jump never runs (5.1 to 6.2);")
    print(f"  the other {len(warnable) - len(unseen)} warned on 4.2 for years, silenced by Python's default filters")
    big = max(out, key=lambda r: r["mech"] + r["interp_sites"])
    print(f"LADDER: {len(HOPS)} pull requests; largest hop {big['hop']} with {big['mech'] + big['interp_sites']} sites; "
          f"at most {max(r['behaviour'] for r in out)} silent behaviour changes per hop")
    if "--json" in sys.argv: json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
