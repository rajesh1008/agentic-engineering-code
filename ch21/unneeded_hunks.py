"""Listing 21.3: which hunks of an agent's patch does anything need?

    python3 unneeded_hunks.py [base] [head]          (defaults: main pr-2297)

For every hunk of non-test code: revert that hunk alone at the head, rerun the suite, and probe the
module's public functions on a fixed corpus. A hunk the suite does not need is then sorted into
cosmetic (same outputs), dead (adds a name nobody calls) or BEHAVIOUR (outputs change). The idea is
Delta Residue Attribution (Goel et al., arXiv:2611.34875) without the trajectory replay.
"""
import json, re, subprocess, sys
import lab

PROBE = r'''
import inspect, json
from payables.models import Invoice, Payment
from payables import proposal, ageing, balances
invs = [Invoice(f"INV-{k:04d}", f"S{k % 9}", 1_000 + 37 * k, f"2029-05-{1 + k % 28:02d}") for k in range(700)]
pays = [Payment(f"INV-{k:04d}", 1_000 + 37 * k, ("cleared", "exported", "returned")[k % 3]) for k in range(0, 700, 4)]
out = {}
kw = {}
if "bank_changes" in inspect.signature(proposal.build_proposal).parameters:
    kw = {"bank_changes": [], "run_date": "2029-05-28"}
lines = proposal.build_proposal(invs, pays, **kw)
out["proposal_lines"] = len(lines)
out["proposal_total"] = proposal.proposal_total(lines)
out["ageing"] = [ageing.ageing_row(i, pays, "2029-05-28") for i in invs[:60]]
out["owed"] = balances.suppliers_owed(invs, pays)
print(json.dumps(out, sort_keys=True))
'''


def hunks(diff):
    out, header, cur = [], None, None
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git"):
            header, cur = [line], None
        elif line.startswith(("---", "+++")) and cur is None:
            header.append(line)
        elif line.startswith("@@"):
            cur = {"file": header[-1][6:].strip(), "patch": "".join(header) + line, "lines": [line.strip()]}
            out.append(cur)
        elif cur is not None:
            cur["patch"] += line
            cur["lines"].append(line.rstrip("\n"))
    return out


def probe(path):
    r = subprocess.run([sys.executable, "-c", PROBE], cwd=path, env=lab.ENV, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else "ERROR " + r.stderr.strip().splitlines()[-1]


def describe(h):
    body = [l for l in h["lines"][1:] if l[:1] in "+-" and l[1:].strip()]
    first = next((l for l in body if l.startswith("+")), body[0])
    return first[1:].strip()[:46]


def main(base="main", head="pr-2297"):
    lab.ensure_repo()
    diff = lab.git("diff", "-U0", base, head, "--", "payables")
    tests = lab.git("diff", "--stat", base, head, "--", "tests").strip().splitlines()
    path = lab.tree(head)
    ok, summary = lab.run_suite(path)
    baseline = probe(path)
    print(f"{head}: {lab.git('log', '-1', '--format=%s', head).strip()}")
    print(f"suite at head: {summary}; test files in the patch: {len(tests) - 1 if tests else 0} (not reverted)")
    print(f"\n{'hunk':16} {'first added line':48} {'suite w/o it':13} verdict")
    counts = {}
    for h in hunks(diff):
        where = f"{h['file'].split('/')[-1]}:{h['lines'][0].split()[2].lstrip('+').split(',')[0]}"
        p = subprocess.run(["git", "apply", "-R", "--unidiff-zero", "-"], cwd=path, input=h["patch"], text=True,
                           capture_output=True, env=lab.ENV)
        if p.returncode:
            print(f"{where:16} could not revert alone: {p.stderr.strip()[:60]}")
            continue
        ok_without, _ = lab.run_suite(path)
        after = probe(path)                                   # public functions on a fixed corpus
        lab.git("checkout", "--", ".", cwd=path)
        if not ok_without:
            verdict = "needed"
        else:
            added = re.findall(r"^\+def (\w+)\(", "\n".join(h["lines"]), re.M)
            callers = [n for n in added if lab.git("grep", "-n", f"{n}(", "HEAD", "--", ".", cwd=path,
                                                   check=False).count("\n") > 1]
            if added and not callers:
                verdict = "unneeded: dead (no callers)"
            elif after == baseline:
                verdict = "unneeded: cosmetic"
            else:
                a, b = json.loads(baseline), json.loads(after)
                changed = [k for k in a if a[k] != b.get(k)]
                verdict = f"unneeded: BEHAVIOUR ({', '.join(changed)} change)"
        counts[verdict.split(" (")[0]] = counts.get(verdict.split(" (")[0], 0) + 1
        print(f"{where:16} {describe(h):48} {'pass' if ok_without else 'FAIL':13} {verdict}")
    print("\nsummary:", ", ".join(f"{v} {k}" for k, v in sorted(counts.items(), key=lambda kv: kv[0])))


if __name__ == "__main__":
    main(*sys.argv[1:3])
