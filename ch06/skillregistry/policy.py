"""Admission policy for a skill registry. Every rule returns a reason code, so a rejection is
an explanation a publisher can act on, and the policy itself is versioned like any other code."""
from dataclasses import dataclass, field
import semver
import scanner
import stats
from manifest import bundle_digest

POLICY = {
    "policy_version": "2026.12.1",
    "permission_ceiling": {
        "first-party": {"read", "write", "exec", "network:allowlist"},
        "partner": {"read", "exec", "network:allowlist"},
        "community": {"read"},
    },
    "url_allowlist": ["kestrel.example", "docs.python.org", "agentskills.io"],
    "min_pass_rate": 0.80,           # golden-task floor for any version
    "regression_alpha": 0.05,        # one-sided test against the previous version
    "noninferiority_margin": 0.10,   # how much worse a new version may be and still be "no worse"
    "min_golden_tasks": 30,
    "quarantine_tiers": {"community"},
}


@dataclass
class Decision:
    name: str
    version: str
    status: str                      # ACCEPT, HOLD, QUARANTINE, REJECT
    reasons: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def line(self):
        r = ", ".join(self.reasons) if self.reasons else "-"
        w = ("; warn: " + ", ".join(self.warnings)) if self.warnings else ""
        return f"{self.name + '@' + self.version:<28} {self.status:<10} {r}{w}"


def evaluate(envelope, bundle, trust, previous, today, policy=POLICY):
    """previous: the manifest of the highest existing version with the same name, or None."""
    m = envelope["manifest"]
    reasons, warns = [], []
    if bundle_digest(bundle) != m["digest"]:
        reasons.append("TAMPERED")
    ok, sig_reasons = trust.check_signatures(envelope, today)
    if not ok:
        reasons += sig_reasons
    elif sig_reasons:
        warns += sig_reasons
    pub = trust.publishers.get(m["publisher"])
    if pub and not trust.in_scope(pub.pid, m["name"]):
        reasons.append("OUT_OF_SCOPE")
    try:
        v = semver.Version(m["version"])
    except ValueError:
        reasons.append("BAD_VERSION")
        v = None
    for rng in [m["compat"].get("harness", "*"), *m["dependencies"].values()]:
        if not semver.valid_range(rng):
            reasons.append("BAD_RANGE")
    if previous is not None and v is not None:
        pv = semver.Version(previous["version"])
        if not v > pv:
            reasons.append("VERSION_NOT_INCREASING")
        elif v.major == pv.major:
            dropped = set(previous["provides"]) - set(m["provides"])
            added = set(m["requires"]["permissions"]) - set(previous["requires"]["permissions"])
            if dropped:
                reasons.append("BREAKING_CHANGE_NEEDS_MAJOR(drops " + ",".join(sorted(dropped)) + ")")
            if added:
                warns.append("NEW_PERMISSIONS(" + ",".join(sorted(added)) + ")")
    if pub:
        extra = set(m["requires"]["permissions"]) - policy["permission_ceiling"][pub.tier]
        if extra:
            reasons.append("PERMISSION_CEILING(" + ",".join(sorted(extra)) + ")")
    findings = scanner.scan(bundle, policy["url_allowlist"])
    for rid in sorted({f[0] for f in findings if f[1] == "high"}):
        reasons.append(f"INJECTION:{rid}")
    for rid in sorted({f[0] for f in findings if f[1] == "medium"}):
        warns.append(f"SCAN:{rid}")
    t = m["tests"]
    status_hint = None
    if t["total"] < policy["min_golden_tasks"]:
        reasons.append(f"TOO_FEW_TESTS({t['total']})")
    elif t["passed"] / t["total"] < policy["min_pass_rate"]:
        reasons.append(f"BELOW_FLOOR({t['passed']}/{t['total']})")
    if previous is not None and not reasons:
        pt = previous["tests"]
        z, pval = stats.regression_z(t["passed"], t["total"], pt["passed"], pt["total"])
        if pval < policy["regression_alpha"]:
            reasons.append(f"REGRESSION(z={z:.2f}, p={pval:.1e})")
        elif not stats.noninferior(t["passed"], t["total"], pt["passed"], pt["total"], policy["noninferiority_margin"]):
            lb = stats.newcombe_lower(t["passed"], t["total"], pt["passed"], pt["total"])
            status_hint = "HOLD"
            warns.append(f"NONINFERIORITY_UNPROVEN(lower bound {lb:+.3f} < -{policy['noninferiority_margin']:.2f})")
    if reasons:
        status = "REJECT"
    elif status_hint:
        status = status_hint
    elif pub and pub.tier in policy["quarantine_tiers"]:
        status = "QUARANTINE"
    else:
        status = "ACCEPT"
    return Decision(m["name"], m["version"], status, reasons, warns)
