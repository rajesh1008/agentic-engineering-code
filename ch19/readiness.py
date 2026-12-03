"""Listing 19.2: check each process's lights-out readiness policy before it may run unattended.
Sections follow Johnson's lights-out.yaml (Harness Engineering, Ch 57); `sandbox` is Kestrel's addition, because an
unattended run has no human to act as the sandbox (Johnson Ch 37). A process that cannot fill every section runs
attended (L0) until it can. Run: python3 readiness.py"""
import glob, os
from factory import parse_yaml, get

REQUIRED = ["owner", "oversight.level", "oversight.gated_steps", "enforcement.mode", "enforcement.strict_rules",
            "enforcement.brake", "bounds.quota", "bounds.concurrency_cap", "bounds.external_call_timeout",
            "gates.policy", "gates.attestations", "gates.output_schemas", "touchpoints",
            "self_improvement.analysis", "self_improvement.change", "self_improvement.history",
            "economics.ledger", "economics.rollup", "economics.drift_signal",
            "observability.audit", "observability.dashboard_tested", "sandbox.profile", "sandbox.fail_closed"]
TOUCHPOINTS = {"contract_approval", "interrupt_resolution", "verdict", "gate_escalation"}


def check(p):
    level = p.get("oversight", {}).get("level", "L4")      # unset means dark (Johnson Ch 58)
    if level in ("L0", "L1"):
        return level, [], "attended by design: every transition waits on a person"
    problems = [f"missing {k}" for k in REQUIRED if get(p, k) is None and k != "oversight.gated_steps"]
    if get(p, "oversight.gated_steps") is None and level == "L2":
        problems.append("L2 with no gated steps")
    tp = set(p.get("touchpoints") or [])
    if tp and not TOUCHPOINTS <= tp:
        problems.append("touchpoints lack " + ", ".join(sorted(TOUCHPOINTS - tp)))
    if p.get("self_improvement", {}).get("change") not in (None, "signer_required"):
        problems.append("self_improvement.change must be signer_required")
    if level in ("L3", "L4") and p.get("enforcement", {}).get("mode") != "strict":
        problems.append(f"{level} needs enforcement.mode strict (default-deny)")
    t = get(p, "bounds.external_call_timeout")
    if isinstance(t, int) and t > 300:
        problems.append("external_call_timeout over 300 s")
    if problems:
        return level, problems, "NOT READY: runs attended (L0) until every line is filled"
    return level, [], f"ready: inner cycle may run dark at {level}, gated steps wait on a signer"


if __name__ == "__main__":
    for path in sorted(glob.glob(os.path.join(os.path.dirname(__file__) or ".", "policies", "*.yaml"))):
        p = parse_yaml(open(path).read())
        level, problems, verdict = check(p)
        print(f"{os.path.basename(path):<22} {p.get('process', '?'):<22} {level}  {verdict}")
        for x in problems:
            print(f"{'':26}- {x}")
