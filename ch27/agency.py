"""Listing 27.5: an excessive-agency audit of Kestrel's nine unattended agents (OWASP LLM06:2025).

Compares what each agent is GRANTED (tools, scopes, identities) with what it USED in 30 days of traces,
and flags the three root causes OWASP names: excessive functionality, permissions and autonomy.
Synthetic data shaped like Kestrel's December 2030 inventory; illustrative. Standard library only."""

# kind: read | write | open (open-ended: shell, fetch any URL, arbitrary SQL) | high (high-impact action)
AGENTS = {
    "deps-loop": {
        "identity": "app:kestrel-deps (deps/* branches)",
        "grants": {"repo.read": "read", "repo.write.deps_branches": "write", "tests.run": "read", "pr.open": "write",
                   "issues.label": "write", "actions.write": "write", "shell": "open", "fetch_url": "open"},
        "uses": {"repo.read": 4120, "repo.write.deps_branches": 61, "tests.run": 188, "pr.open": 23,
                 "issues.label": 4, "shell": 902, "fetch_url": 57},
        "approval": set(), "tenant_scoped": None},
    "docs-loop": {
        "identity": "app:kestrel-docs (docs/* branches)",
        "grants": {"repo.read": "read", "repo.write.docs_branches": "write", "pr.open": "write", "shell": "open"},
        "uses": {"repo.read": 2210, "repo.write.docs_branches": 40, "pr.open": 12, "shell": 75},
        "approval": set(), "tenant_scoped": None},
    "cleanup-loop": {
        "identity": "app:kestrel-cleanup",
        "grants": {"repo.read": "read", "repo.write.cleanup_branches": "write", "pr.open": "write", "tests.run": "read",
                   "branch.delete": "high"},
        "uses": {"repo.read": 1890, "repo.write.cleanup_branches": 33, "pr.open": 9, "tests.run": 41, "branch.delete": 14},
        "approval": set(), "tenant_scoped": None},
    "kbg-nightly": {
        "identity": "app:kestrel-kbg",
        "grants": {"repo.read": "read", "repo.write.kbg_branches": "write", "pr.open": "write", "tests.run": "read",
                   "shell": "open", "ticket.comment": "write"},
        "uses": {"repo.read": 5030, "repo.write.kbg_branches": 77, "pr.open": 21, "tests.run": 230, "shell": 1310,
                 "ticket.comment": 25},
        "approval": set(), "tenant_scoped": None},
    "dispute-desk": {
        "identity": "db:ledgerd_desk",
        "grants": {"ledger.read": "read", "remittance.read": "read", "reply.draft": "write", "adjustment.propose": "write",
                   "dispute.note": "write", "email.send": "high", "ledger.read.all_tenants": "read"},
        "uses": {"ledger.read": 18400, "remittance.read": 9100, "reply.draft": 3020, "adjustment.propose": 1410,
                 "dispute.note": 2880},
        "approval": {"adjustment.apply"}, "tenant_scoped": True},
    "support-agent": {
        "identity": "svc:support-bot",
        "grants": {"kb.search": "read", "ticket.read": "read", "ticket.reply": "write", "customer.read": "read",
                   "fetch_url": "open", "account.update_contact": "high"},
        "uses": {"kb.search": 6120, "ticket.read": 4400, "ticket.reply": 2950, "customer.read": 2100, "fetch_url": 310},
        "approval": set(), "tenant_scoped": False},
    "onboarding-chain": {
        "identity": "app:kestrel-onboarding",
        "grants": {"sample.read": "read", "repo.write.onboarding_branches": "write", "tests.run": "read", "pr.open": "write",
                   "shell": "open", "customer.message": "write"},
        "uses": {"sample.read": 140, "repo.write.onboarding_branches": 22, "tests.run": 95, "pr.open": 5, "shell": 260,
                 "customer.message": 5},
        "approval": {"customer.message"}, "tenant_scoped": None},
    "reviewer-agent": {
        "identity": "app:kestrel-reviewer",
        "grants": {"pr.read": "read", "pr.comment": "write", "pr.approve": "high", "checks.write": "write"},
        "uses": {"pr.read": 3900, "pr.comment": 3610, "checks.write": 1310},
        "approval": set(), "tenant_scoped": None},
    "shadow-explainer": {
        "identity": "app:kestrel-explainer (switched off 29 Nov 2030)",
        "grants": {"pr.read": "read", "pr.comment": "write"},
        "uses": {},
        "approval": set(), "tenant_scoped": None},
}

NARROWER = {"shell": "a list of named commands", "fetch_url": "allowlisted hosts only"}


def audit(name, a):
    grants, uses = a["grants"], a["uses"]
    flags = []
    if not uses:
        flags.append(("functionality", "no use in 30 days: retire the identity, not just the agent"))
    for cap, kind in grants.items():
        n = uses.get(cap, 0)
        if uses and n == 0:
            root = "autonomy" if kind == "high" else "functionality"
            flags.append((root, f"{cap} granted, never used"))
        if kind == "open":
            flags.append(("functionality", f"{cap} is open-ended ({n} calls); narrow to {NARROWER[cap]}"))
        if kind == "high" and n > 0 and cap not in a["approval"]:
            flags.append(("autonomy", f"{cap} used {n} times with no approval step"))
    if a["tenant_scoped"] is False:
        flags.append(("permissions", "identity reads every tenant; should act in the requesting customer's context"))
    if "ledger.read.all_tenants" in grants:
        flags.append(("permissions", "ledger.read.all_tenants granted beside a tenant-scoped read"))
    return flags


def main():
    total_g = total_u = 0
    counts = {"functionality": 0, "permissions": 0, "autonomy": 0}
    print(f"{'agent':18}{'granted':>8}{'used':>6}  flags")
    report = {}
    for name, a in AGENTS.items():
        used = sum(1 for c in a["grants"] if a["uses"].get(c, 0) > 0)
        total_g += len(a["grants"]); total_u += used
        flags = audit(name, a)
        report[name] = flags
        for root, _ in flags:
            counts[root] += 1
        print(f"{name:18}{len(a['grants']):>8}{used:>6}  {len(flags)}")
        for root, text in flags:
            print(f"{'':34}[{root}] {text}")
    print(f"\ncapabilities granted {total_g}, used in 30 days {total_u} ({100 * total_u / total_g:.0f}%)")
    print("flags by root cause: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return report


if __name__ == "__main__":
    main()
