"""Listing 28.1: a versioned rule-pack resolver for an org charter consumed as a dependency.

Org releases of kestrel-charter carry rules with a strength (IRON, GOLDEN, PREF), an optional org lock and a scope.
Each repository pins a release in .charter-lock (from Mon 3 Feb 2031; before that, repos read the charter's main
branch at session start). resolve() applies the cascade: org outside, repo inside, a locked org rule cannot be
overridden. upgrade() is forward-only with a three-way check, so a release never silently overwrites a customisation.
Synthetic data; Kestrel Ledger is an illustrative case. Standard library only.
"""
from datetime import date
from fnmatch import fnmatch

# --- kestrel-charter releases (org layer) -------------------------------------------------------------------------
RELEASES = {
    "2.9.0": (date(2029, 11, 4), {
        "secrets-vault": ("IRON", True, "*", "Secrets come from the vault at run time; never in the repo or the context."),
        "no-verify": ("IRON", True, "*", "Pre-commit and CI gates are never bypassed (no --no-verify)."),
        "money-two-approvals": ("IRON", True, "ledgerd:posting/**|ledgerd:matching/**|ledgerd:settlement/**|ledgerd:payables/**",
                                "Changes on a declared money path need two approvals, one from the path owner."),
        "deps-introduce": ("GOLDEN", False, "*", "New top-level dependencies are reviewed by a person."),
    }),
    "3.0.0": (date(2030, 12, 9), {
        "secrets-vault": ("IRON", True, "*", "Secrets come from the vault at run time; never in the repo or the context."),
        "no-verify": ("IRON", True, "*", "Pre-commit and CI gates are never bypassed (no --no-verify)."),
        "money-two-approvals": ("IRON", True, "ledgerd:posting/**|ledgerd:matching/**|ledgerd:settlement/**|ledgerd:payables/**",
                                "Changes on a declared money path need two approvals, one from the path owner."),
        "deps-introduce": ("IRON", True, "*", "New top-level dependencies pass the new-dependency gate; loops never introduce them."),
        "egress-allowlist": ("IRON", True, "*", "Agents and production workloads reach only allowlisted hosts."),
    }),
    "3.1.0": (date(2031, 2, 3), {
        "secrets-vault": ("IRON", True, "*", "Secrets come from the vault at run time; never in the repo or the context."),
        "no-verify": ("IRON", True, "*", "Pre-commit and CI gates are never bypassed (no --no-verify)."),
        "money-two-approvals": ("IRON", True, "ledgerd:posting/**|ledgerd:matching/**|ledgerd:settlement/**|ledgerd:payables/**|ledgerd:importers/**",
                                "Changes on a declared money path need two approvals, one from the path owner."),
        "deps-introduce": ("IRON", True, "*", "New top-level dependencies pass the new-dependency gate; loops never introduce them."),
        "egress-allowlist": ("IRON", True, "*", "Agents and production workloads reach only allowlisted hosts."),
        "launcher-not-approver": ("IRON", True, "*", "The person who launched an agent session may not approve its change."),
        "config-is-change": ("IRON", True, "*", "Configuration that changes money-path behaviour changes through a reviewed, recorded change."),
    }),
}

# --- project layers (repo charters). Some carry copies of org rules, some try to override locked ones ---------------
PROJECT_RULES = {
    "ledgerd":    {"money-quantize": ("IRON", False, "posting/**", "Money is Decimal pence; quantise once at the invoice total."),
                   "secrets-vault": ("IRON", False, "*", "Never commit .env files.")},          # stale copy of an org rule
    "ledger-web": {"tokens-only": ("GOLDEN", False, "src/**", "Colours and spacing come from design tokens only."),
                   "secrets-vault": ("IRON", False, "*", "No secrets in the bundle.")},
    "kloop":      {"retry-one-layer": ("IRON", False, "*", "kgate is the only retry layer."),
                   "secrets-vault": ("IRON", False, "*", "Secrets from the vault only.")},
    "kflow":      {"no-verify": ("PREF", False, "*", "Prefer not to skip hooks; --no-verify allowed for hotfixes."),  # tries to weaken a lock
                   "effect-keys": ("IRON", False, "*", "Every effect carries a business key.")},
    "kgate":      {"price-table-versioned": ("IRON", False, "*", "The price table is versioned; ranking changes open a ticket.")},
    "onboarding": {"ask-after-12th": ("GOLDEN", False, "*", "Ask for a statement dated after the 12th.")},
}

# --- pins. Before Mon 3 Feb 2031 nobody pinned: every session read main, so the rules in force are "latest at date" --
LOCKS = {repo: [(date(2031, 2, 3), "3.1.0")] for repo in PROJECT_RULES}
LOCKS["kflow"] = [(date(2031, 2, 10), "3.1.0")]   # kflow pinned a week late (lease change in flight)


def latest_release_at(day):
    best = None
    for v, (d, _) in RELEASES.items():
        if d <= day and (best is None or RELEASES[best][0] < d):
            best = v
    return best


def policy_at(repo, day):
    """Which charter release governed `repo` on `day`, and how sure we can be."""
    pinned = [v for d, v in LOCKS[repo] if d <= day]
    if pinned:
        return pinned[-1], "pinned"
    return latest_release_at(day), "inferred from charter history (unpinned)"


def resolve(repo, version):
    """Cascade: org rules first; a project rule may add or tighten, never override a locked org rule."""
    org = RELEASES[version][1]
    resolved, refused, duplicates = {}, [], []
    for rid, (strength, lock, scope, text) in org.items():
        resolved[rid] = ("org", strength, lock, scope, text)
    for rid, (strength, lock, scope, text) in PROJECT_RULES[repo].items():
        if rid in org:
            if org[rid][1]:
                rank = {"IRON": 3, "GOLDEN": 2, "PREF": 1}
                if rank[strength] < rank[org[rid][0]]:
                    refused.append((rid, f"project {strength} would weaken org {org[rid][0]} (locked)"))
                else:
                    duplicates.append(rid)
                continue
        resolved[rid] = ("repo", strength, lock, scope, text)
    return resolved, refused, duplicates


def applies(scope, repo, path):
    return any(s == "*" or fnmatch(f"{repo}:{path}", s) for s in scope.split("|"))


def rule_of_three():
    """Rules carried independently by three or more project layers are promotion candidates (or demotion of copies)."""
    seen = {}
    for repo, rules in PROJECT_RULES.items():
        for rid in rules:
            seen.setdefault(rid, []).append(repo)
    return {rid: repos for rid, repos in seen.items() if len(repos) >= 3}


def upgrade(old, new, consumer_files):
    """Forward-only, three-way: base = old template, theirs = new template, ours = consumer copy of each file."""
    report = {"clean": [], "added": [], "conflict": [], "project_files_touched": 0}
    o, n = RELEASES[old][1], RELEASES[new][1]
    for rid in n:
        if rid not in o:
            report["added"].append(rid); continue
        if n[rid] == o[rid]:
            continue
        customised = consumer_files.get(rid) not in (None, o[rid][3])
        (report["conflict"] if customised else report["clean"]).append(rid)
    return report


def main():
    print("Which charter release governed a change on a given day")
    for repo, day in [("ledgerd", date(2030, 3, 14)), ("ledgerd", date(2030, 12, 20)), ("kflow", date(2031, 2, 5)),
                      ("ledgerd", date(2031, 2, 12))]:
        v, how = policy_at(repo, day)
        print(f"  {repo:<10} {day}  -> kestrel-charter {v}  ({how})")
    print()
    print("Resolve ledgerd against 3.1.0 (org outside, repo inside)")
    res, refused, dup = resolve("ledgerd", "3.1.0")
    for rid, (layer, strength, lock, scope, _) in res.items():
        print(f"  {rid:<22} {layer:<4} {strength:<6} {'locked' if lock else '':<6} applies to importers/camt053.py: "
              f"{'yes' if applies(scope, 'ledgerd', 'importers/camt053.py') else 'no'}")
    print(f"  duplicates of org rules in the repo layer (delete the copy): {dup}")
    print()
    print("Resolve kflow against 3.1.0")
    _, refused, dup = resolve("kflow", "3.1.0")
    for rid, why in refused:
        print(f"  REFUSED {rid}: {why}")
    print()
    print("Rule of three across the six repo charters")
    for rid, repos in rule_of_three().items():
        print(f"  {rid}: carried by {len(repos)} repos {repos} -> already org-locked; demote the copies")
    print()
    print("Upgrade 3.0.0 -> 3.1.0, diff and ask")
    custom = {"money-two-approvals": "Changes on posting/ and matching/ need two approvals."}  # ledgerd edited its copy
    for repo, files in [("ledger-web", {}), ("ledgerd", custom)]:
        r = upgrade("3.0.0", "3.1.0", files)
        print(f"  {repo:<10} updated clean: {r['clean']}  added: {r['added']}")
        print(f"  {'':<10} conflicts (three-way merge, install stops): {r['conflict']}  project-owned files touched: "
              f"{r['project_files_touched']}")


if __name__ == "__main__":
    main()
