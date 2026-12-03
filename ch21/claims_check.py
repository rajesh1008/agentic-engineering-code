"""Listing 21.2: treat a pull-request description as a list of claims, and check each one.

    python3 claims_check.py prs/pr2291_agent.md pr-2291 [base]

Rules (Kestrel's review-evidence rules from June 2029, simplified):
  R1 a claim about the code cites file:line (optionally ref:file:line); the citation must resolve at the
     head (or the named ref) and the cited line must contain the identifier in backticks, or failing
     that at least one word the claim uses
  R2 a "no behaviour change" claim is checked, not believed: the deleted-vs-replacement differential runs
  R3 a test-count claim must match a fresh run of the suite at the head
  R4 "outside expected scope" must agree with the diff and the ticket's expected scope
  R5 "least sure about" may not be empty
"""
import re, sys
import lab
import consolidation_check as cc

CITE = re.compile(r"\(((?:[\w.-]+:)?[\w/.-]+\.py):(\d+)\)")
NO_CHANGE = re.compile(r"no behaviour change|behaviour unchanged|refactor only|no functional change", re.I)


def sections(text):
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = line[3:].strip().lower()
            out[cur] = []
        elif cur and line.strip():
            out[cur].append(line.strip().lstrip("- ").strip())
    return out


STOP = {"still", "the", "and", "with", "that", "this", "their", "from", "into", "now", "does", "when"}


def words(claim):
    """Words of four or more letters in a claim, minus the citation and filler."""
    return {w for w in re.findall(r"[a-z_]{4,}", CITE.sub("", claim).lower()) if w not in STOP}


def resolve(spec, line_no, head):
    ref, path = (spec.split(":", 1) if spec.count(":") else (head, spec))
    try:
        lines = lab.git("show", f"{ref}:{path}").splitlines()
    except SystemExit:
        return None, f"{path} does not exist at {ref}"
    if not 1 <= line_no <= len(lines):
        return None, f"{path} has {len(lines)} lines at {ref}"
    return lines[line_no - 1], None


def check(body_path, head, base="main"):
    lab.ensure_repo()
    text = open(body_path).read()
    sec = sections(text)
    ticket = open(lab.os.path.join(lab.HERE, "prs", "KES-1462.ticket")).read()
    expected = set(re.search(r"expected scope: (.*)", ticket).group(1).split())
    findings, passed = [], []
    claims = sec.get("what this does", []) + sec.get("acceptance criteria", [])
    for claim in claims:
        short = claim if len(claim) < 70 else claim[:67] + "..."
        cites = CITE.findall(claim)                       # (path.py:NN) or (ref:path.py:NN)
        if NO_CHANGE.search(claim):                       # R2: a behaviour claim is tested, not cited
            reps = cc.replacements(lab.git("diff", "-U0", base, head))
            old_tree, new_tree = lab.tree(base), lab.tree(head)
            bad = []
            for name, (path, new) in reps.items():
                o = lab.probe(old_tree, f"{cc.module_of(path)}:{name}", lab.balance_cases())
                n = lab.probe(new_tree, f"payables.balances:{new}", lab.balance_cases())
                k = sum(1 for a, b in zip(o, n) if a != b)
                if k:
                    bad.append(f"{path}::{name} vs {new} differ on {k} of {len(o)} cases")
            if bad:
                findings.append(("R2", short, "contradicted: " + "; ".join(bad)))
            else:
                passed.append(("R2", short))
            continue
        if not cites:                                     # R1: a claim about code carries a citation
            findings.append(("R1", short, "no file:line citation"))
            continue
        for spec, n in cites:
            line, err = resolve(spec, int(n), head)       # git show <head>:<path>, then line n
            idents = re.findall(r"`(\w+)`", claim)
            if err:
                findings.append(("R1", short, err))
            elif idents and not any(i in line for i in idents):
                findings.append(("R1", short, f"{spec}:{n} is {line.strip()!r}, not {idents[0]}"))
            elif not idents and not any(w in line.lower() for w in words(claim)):
                findings.append(("R1", short, f"{spec}:{n} is {line.strip()!r}: nothing the claim talks about"))
            else:
                passed.append(("R1", short + f"  [{spec}:{n}: {line.strip()[:40]}]"))
    for claim in sec.get("tests", []):
        m = re.search(r"(\d+) tests? pass", claim)
        ok, summary = lab.run_suite(lab.tree(head))
        ran = int(re.search(r"Ran (\d+)", summary).group(1))
        if m and int(m.group(1)) != ran:
            findings.append(("R3", claim, f"suite at {head} ran {ran} tests"))
        elif m:
            passed.append(("R3", claim))
    touched = set(lab.git("diff", "--name-only", base, head).split())
    said_none = any(s.lower().startswith("none") for s in sec.get("outside expected scope", []))
    outside = touched - expected
    if said_none and outside:
        findings.append(("R4", "Outside expected scope: None", f"diff also touches {sorted(outside)}"))
    else:
        passed.append(("R4", f"scope: {len(touched)} files touched, {len(outside)} outside the ticket's list"))
    if not sec.get("least sure about"):
        findings.append(("R5", "Least sure about", "empty"))
    else:
        passed.append(("R5", "least sure about: " + sec["least sure about"][0]))
    print(f"{body_path} against {head}: {len(claims)} claims, {len(findings)} findings")
    for rule, what in passed:
        print(f"  ok   {rule}  {what}")
    for rule, what, why in findings:
        print(f"  FAIL {rule}  {what}\n             -> {why}")
    print("verdict:", "NOT READY FOR REVIEW" if findings else "ready for a person")
    return findings


if __name__ == "__main__":
    check(*sys.argv[1:4])
