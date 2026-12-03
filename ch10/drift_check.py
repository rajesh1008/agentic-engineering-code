"""Spec-anchored linkage check: does the code still answer to the spec, and the tests to the code's spec?
Run in CI on every change to matching/ or matching/spec/. Exit 1 on any finding.
Usage: python3 drift_check.py [root]   (root holds spec/, generated/ and impl/final.py)"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from spec_compile import parse, scenario_hash

def check(root):
    root = Path(root)
    text = (root / "spec/matching_rules.feature").read_text()
    rules, scenarios = parse(text)
    version = re.search(r"Spec-Version: (\S+)", text)[1]
    decisions = re.findall(r"^(D-\d+)", (root / "spec/decisions.md").read_text(), re.M)
    gen = (root / "generated/test_spec.py").read_text()
    gen_version = re.search(r"# spec-version: (\S+)", gen)[1]
    gen_hash = dict(re.findall(r"# scenario (\S+) (\w+)", gen))
    code = (root / "impl/final.py").read_text()
    tags = set(re.findall(r"(?:MR|D)-\d+", " ".join(re.findall(r"# spec: (.*)", code))))
    findings = []
    if gen_version != version:
        findings.append(("stale", f"generated tests are for spec {gen_version}; spec is {version}"))
    for sc in scenarios:
        h = gen_hash.get(sc["id"])
        if h is None:
            findings.append(("uncompiled", f"{sc['id']} is in the spec but has no generated test"))
        elif h != scenario_hash(sc):
            findings.append(("stale", f"{sc['id']} changed since the tests were generated"))
    for sid in sorted(set(gen_hash) - {sc["id"] for sc in scenarios}):
        findings.append(("orphan", f"generated test {sid} has no scenario in the spec"))
    for rid in rules:
        if not any(sc["rule"] == rid for sc in scenarios):
            findings.append(("unexampled", f"{rid} has no scenario, so nothing tests it"))
    for rid in rules + decisions:
        if rid not in tags:
            findings.append(("untraced", f"{rid} has no '# spec:' tag in impl/final.py"))
    for t in sorted(tags - set(rules) - set(decisions)):
        findings.append(("dangling", f"impl/final.py cites {t}, which the spec does not define"))
    return version, len(rules), len(scenarios), len(decisions), findings

def main(root="."):
    version, nr, ns, nd, findings = check(root)
    print(f"drift check: spec {version}, {nr} rules, {ns} scenarios, {nd} decisions")
    for kind, msg in findings:
        print(f"  {kind:<12}{msg}")
    print(f"  {len(findings)} finding(s)" if findings else "  linked: every rule and decision traced, every scenario compiled and current")
    return 1 if findings else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
