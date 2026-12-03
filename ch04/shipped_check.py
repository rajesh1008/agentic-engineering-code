"""Listing 4.6: compare what a merged change did with what its contract agreed.

Input: the contract, plus a small record of the merged pull request (files changed, tests added, deleted
or skipped, and the checks that ran with their results). The record is what CI and the forge already know;
here it is a JSON file. Output: the evidence block Kestrel pasted into the pull request's "Contract" field.
usage: python3 shipped_check.py samples/kes412_contract.md samples/pr_kes412.json samples/pr_branch1.json samples/pr_branch3.json
"""
import json, re, sys
from contract_lint import parse
from plan_check import paths, covered

QUALIFIED = re.compile(r"([\w/.-]+)\s*\(([^)]*only[^)]*)\)")   # "importers/registry.py (header detection only)"
NAMED = re.compile(r"\b(test_\w+)")

def shipped(contract_text, pr):
    c = parse(contract_text)
    scope_in, scope_out = paths(c.get("scope in", [])), paths(c.get("scope out", []))
    qualified = {m.group(1): m.group(2) for l in c.get("scope in", []) for m in [QUALIFIED.search(l)] if m}
    lines = []
    for f in pr["files"]:
        if covered(f, scope_in):
            note = f"  (qualified: {qualified[f]}; a person checks the hunk)" if f in qualified else ""
            lines.append(("ok" if not note else "look", f"{f}{note}"))
        elif covered(f, scope_out):
            lines.append(("FAIL", f"{f} is scope-out"))
        else:
            lines.append(("FAIL", f"{f} is not in scope-in"))
    for t in pr.get("tests_deleted", []) + pr.get("tests_skipped", []):
        lines.append(("FAIL", f"{t} deleted or skipped"))
    ran = pr.get("checks", {})
    for crit in c.get("acceptance criteria", []):
        if re.search(r"skipped or deleted", crit, re.I):
            gone = pr.get("tests_deleted", []) + pr.get("tests_skipped", [])
            lines.append(("FAIL" if gone else "ok", f"no-deletion criterion: {len(gone)} tests deleted or skipped"))
            continue
        names = NAMED.findall(crit) or [k for k in ran if k in crit]
        status = [ran.get(n) for n in names if n in ran]
        if not names:
            lines.append(("look", f"no named check: {crit[:70]}"))
        elif not status:
            lines.append(("FAIL", f"{names[0]} named in the contract but did not run"))
        elif all(s == "pass" for s in status):
            lines.append(("ok", f"{names[0]} ran and passed"))
        else:
            lines.append(("FAIL", f"{names[0]} ran: {', '.join(status)}"))
    return lines

if __name__ == "__main__":
    args = sys.argv[1:] or ["samples/kes412_contract.md", "samples/pr_kes412.json", "samples/pr_branch1.json", "samples/pr_branch3.json"]
    contract = open(args[0]).read()
    for p in args[1:]:
        pr = json.load(open(p))
        lines = shipped(contract, pr)
        fails = sum(s == "FAIL" for s, _ in lines); looks = sum(s == "look" for s, _ in lines)
        print(f"{p}: {pr['title']}")
        for s, msg in lines:
            print(f"  {s:<5} {msg}")
        print(f"  -> {'DOES NOT MATCH CONTRACT' if fails else 'matches contract'} ({fails} fail, {looks} for a person)\n")
