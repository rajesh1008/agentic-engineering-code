"""The three-question test for an AI-assisted change: who decided, under what constraints, with what evidence.
Reads PR metadata (here, JSON files exported from the forge) and prints a verdict per PR.
Run:  python3 steer_check.py prs/*.json
"""
import json, sys, re

OWNER_ROLES = ("code-owner", "maintainer")

def who_decided(pr):
    humans = [a for a in pr["approvals"] if not a["user"].startswith("agent:")]
    owners = [a for a in humans if a["role"].startswith(OWNER_ROLES)]
    if owners:
        return True, f"approved by {owners[0]['user']} ({owners[0]['role']})"
    if humans:
        return False, f"approved by {humans[0]['user']}, who does not own this code"
    return False, "no human approval"

def constraints(pr):
    refs = [l for l in pr["links"] if re.match(r"(specs/|AGENTS\.md|adr/|ADR-)", l)]
    return (bool(refs), ", ".join(refs) if refs else "no spec, rule or ADR referenced")

def evidence(pr):
    c = pr["checks"]
    have = [k for k in ("tests", "lint", "semgrep") if k in c]
    ok = c.get("ci") == "passed" and "tests" in have and ("rationale" in pr["body"].lower() or "INC-" in pr["body"])
    detail = f"ci={c.get('ci')}, " + (", ".join(f"{k}: {c[k]}" for k in have) or "no test or scan results")
    return ok, detail + ("" if ok else "; no recorded rationale" if c.get("ci") == "passed" else "")

for path in sys.argv[1:]:
    pr = json.load(open(path))
    results = [("Who decided?", *who_decided(pr)), ("Constraints?", *constraints(pr)), ("Evidence?", *evidence(pr))]
    verdict = "STEERED" if all(r[1] for r in results) else "VIBED"
    print(f"PR #{pr['number']} {pr['title']!r} (+{pr['lines_added']} lines): {verdict}")
    for q, ok, why in results:
        print(f"   {'ok ' if ok else 'NO '} {q:<13} {why}")
