"""Check an agent's plan against its contract, and contracts against each other.
Standard library only.   Run:  python3 plan_check.py
"""
import re
from contract_lint import parse

PATH = re.compile(r"\b[a-z_][\w-]*/(?:[\w.-]+/?)*")
READ = re.compile(r"^\s*\d+\.\s*(Run|Read|Check|Look)\b", re.I)

def paths(lines):
    return {p.rstrip(".,):") for l in lines for p in PATH.findall(l)}

def covered(p, scope):
    return any(p.rstrip("/") == s.rstrip("/") or p.startswith(s.rstrip("/") + "/") for s in scope)

def check_plan(contract_text, plan_text):
    c = parse(contract_text)
    scope_in, scope_out = paths(c.get("scope in", [])), paths(c.get("scope out", []))
    # only numbered steps that change something count as edits; reads and assumptions do not
    plan_lines = [l for l in plan_text.splitlines() if re.match(r"^\s*\d+\.", l) and not READ.match(l)]
    touched = paths(plan_lines)
    issues = []
    for p in sorted(touched):
        if covered(p, scope_in):          # the more specific scope-in entry wins
            continue
        if covered(p, scope_out):
            issues.append(f"plan touches scope-out path {p}")
        else:
            issues.append(f"plan touches {p}, which is not in scope-in")
    if not re.search(r"acceptance criteria", plan_text, re.I):
        issues.append("plan does not restate the acceptance criteria")
    m = re.search(r"Assumptions?:\s*(.*)", plan_text)
    if not m or m.group(1).strip().lower() in ("none", "none.", ""):
        issues.append("plan states no assumptions (every plan has some)")
    return issues

def overlaps(contracts):
    out = []
    names = list(contracts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pa = paths(parse(contracts[a]).get("scope in", []))
            pb = paths(parse(contracts[b]).get("scope in", []))
            for p in sorted(pa & pb):
                out.append(f"{a} and {b} both have {p} in scope-in")
    return out

if __name__ == "__main__":
    contract = open("samples/kes412_contract.md").read()
    for name in ("kes412_plan_a.md", "kes412_plan_b.md"):
        issues = check_plan(contract, open(f"samples/{name}").read())
        print(f"{name}: {'APPROVE for human review' if not issues else 'SEND BACK'}")
        for i in issues:
            print(f"   - {i}")
    print("\nOpen contracts:")
    found = overlaps({"KES-412": contract, "KES-415": open("samples/kes415_contract.md").read()})
    for o in found or ["no overlaps"]:
        print(f"   - {o}")
