#!/usr/bin/env python3
"""Listing 11.3: turn three promises from Chapters 8 and 10 into a CI gate.

  EC  every tool error follows the error contract (Chapter 8): isError true, one line per problem starting with the
      tool name in brackets, the argument named, the value received, no stack trace, and a last line saying
      whether anything changed
  TS  the tool-safety matrix has exactly one row per tool, and a write tool's row is consistent with its schema
  AP  files that need two approvals got them, from people, including the owner (spec files, profiles, the matrix)

usage: python3 contract_gate.py [--pr N]       (no --pr: check every open PR in fixture/prs/open_prs.json)
One line per finding, location first, rule in brackets, then what to do. Exit 1 if any finding."""
import csv, fnmatch, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fixture", "kestrel-ledger"))
import server

SRV = "kestrel-ledger/server.py"
MATRIX = "kestrel-ledger/tool-safety-matrix.csv"


def bad_calls(name):
    """For each argument: leave it out (if required) and give it a value that breaks its rule."""
    props, req = server.TOOLS[name]["schema"]["properties"], server.TOOLS[name]["schema"]["required"]
    good = {k: (p.get("example") if p.get("type") == "string" else p.get("example", 1)) for k, p in props.items() if k in req}
    for k in req:
        yield k, "missing", {a: v for a, v in good.items() if a != k}
    for k, p in props.items():
        if "pattern" in p:
            yield k, "bad value", {**good, k: "x" + str(p.get("example", ""))[1:] + "!"}
        if "maximum" in p:
            yield k, "too large", {**good, k: p["maximum"] + 1}


def check_errors():
    out = []
    for name in server.TOOLS:
        for arg, how, args in bad_calls(name):
            r = server.call(name, args)
            text, where = r["content"], f"{SRV}:{name}"
            lines = text.splitlines()
            probs = []
            if not r["isError"]:
                probs.append("returned isError false")
            if "Traceback" in text:
                probs.append("sent a stack trace to the model")
            if not lines or not lines[0].startswith(f"[{name}]"):
                probs.append(f"first line does not start with [{name}]")
            if arg not in text:
                probs.append(f"does not name the argument '{arg}'")
            if not lines or not re.search(r"(nothing was changed|changed: )", lines[-1], re.I):
                probs.append("does not say whether anything changed")
            if probs:
                out.append(f"{where} [EC] {arg} {how}: " + "; ".join(probs) +
                           ". Return errors through the server template's _check() so the model reads which argument "
                           "broke which rule and that nothing changed (Chapter 8 error contract)")
    return out


def check_matrix():
    rows = {r["tool"]: r for r in csv.DictReader(open(os.path.join(HERE, "fixture", MATRIX)))}
    out = []
    for name, t in server.TOOLS.items():
        r = rows.get(name)
        if r is None:
            out.append(f"{MATRIX}:{name} [TS] no row for {name}. Add one (reads, writes, idempotent, scope, approval) in "
                       f"the same PR as the tool, before the code is reviewed")
            continue
        if t["writes"]:
            has_key = "idempotency_key" in t["schema"]["properties"]
            if r["writes"] in ("", "none"):
                out.append(f"{MATRIX}:{name} [TS] row says the tool writes nothing but the server marks it as a write")
            if r["idempotent"] == "key" and not has_key:
                out.append(f"{MATRIX}:{name} [TS] row says idempotent by key but the schema has no idempotency_key")
            if r["idempotent"] != "yes" and not has_key and not r["approval"]:
                out.append(f"{MATRIX}:{name} [TS] a write that is not idempotent needs an idempotency_key argument or an "
                           f"approval step")
            if r["scope"] == "ledger:read":
                out.append(f"{MATRIX}:{name} [TS] a write tool cannot run under ledger:read")
    for name in rows:
        if name not in server.TOOLS:
            out.append(f"{MATRIX}:{name} [TS] row for a tool the server does not define. Delete the row or restore the "
                       f"tool; a matrix that lists ghosts is not read")
    return out


def rules():
    for line in open(os.path.join(HERE, "fixture", "approval-rules.txt")):
        if line.strip() and not line.startswith("#"):
            glob, n, owner = line.split()
            yield glob, int(n), (None if owner == "-" else owner)


def check_pr(pr):
    out, need, owners = [], 1, set()
    for f in pr["files"]:
        for glob, n, owner in rules():            # first matching rule wins, most specific first
            if fnmatch.fnmatch(f, glob):
                if n > need: need = n
                if owner: owners.add(owner)
                break
    people = [a for a in pr["approvals"] if not a.startswith("agent:") and a != pr["author"]]
    loc = f"PR #{pr['pr']}"
    if len(people) < need:
        out.append(f"{loc} [AP] needs {need} approvals from people for {', '.join(pr['files'])}; has {len(people)} "
                   f"({', '.join(people) or 'none'})")
    for o in sorted(owners - set(people)):
        out.append(f"{loc} [AP] needs an approval from {o}, owner of a file this PR changes")
    spec = [f for f in pr["files"] if "/spec/" in f]
    code = [f for f in pr["files"] if "/spec/" not in f and f.startswith(("matching/", "posting/"))]
    if pr["author"].startswith("agent:") and spec and code:
        out.append(f"{loc} [AP] agent PR changes a spec and the code it governs ({spec[0]}, {code[0]}). Split it, or "
                   f"label it spec-first so the reviewer reads the spec diff before the code (Chapter 10)")
    if SRV in pr["files"] and MATRIX not in pr["files"]:
        out.append(f"{loc} [AP] changes {SRV} without touching {MATRIX}. If a tool was added or changed, its row "
                   f"changes in the same PR")
    return out


def main(argv):
    prs = json.load(open(os.path.join(HERE, "fixture", "prs", "open_prs.json")))
    if "--pr" in argv:
        prs = [p for p in prs if p["pr"] == int(argv[argv.index("--pr") + 1])]
    found = check_errors() + check_matrix()
    for pr in prs:
        found += check_pr(pr)
    print("\n".join(found)) if found else None
    print(f"-- {len(found)} findings: EC {sum('[EC]' in f for f in found)}, TS {sum('[TS]' in f for f in found)}, "
          f"AP {sum('[AP]' in f for f in found)}; {len(server.TOOLS)} tools, {len(prs)} PRs checked")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
