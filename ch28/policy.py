"""Listing 28.2: policy as code with decision levels, tests that ship with the policy, and segregation of duties
across conversations.

A request is (principal, on_behalf_of, action, resource, context). Rules carry an effect and a decision level:
L0 forbidden, L1 a named person approves first, L2 act then review, L3 autonomous. Deny overrides allow; no matching
rule means deny. The segregation-of-duties rule is keyed on the human principal behind the request, not on the
conversation or the agent, because the same person can start a payment run in one chat and approve it in another.
Synthetic data; Kestrel Ledger is an illustrative case. Standard library only.
"""
import random
from fnmatch import fnmatch

POLICY_VERSION = "kestrel-charter 3.1.0 / policies/actions.yaml"

RULES = [  # (id, effect, level, principal kind, action, resource glob, condition)
    ("P01", "deny",  "L0", "agent", "db.delete",        "prod:*",               None),
    ("P02", "deny",  "L0", "agent", "git.push",         "*:main",               None),
    ("P03", "allow", "L1", "agent", "deploy",           "prod:*",               None),
    ("P04", "allow", "L1", "agent", "config.write",     "registry:format/*",    None),
    ("P05", "allow", "L2", "agent", "pr.open",          "ledgerd:*",            None),
    ("P06", "allow", "L3", "agent", "pr.open",          "ledgerd:docs/*",       None),
    ("P07", "allow", "L3", "agent", "deps.upgrade",     "*",                    "within_pinned_range"),
    ("P08", "deny",  "L0", "agent", "deps.introduce",   "*",                    "unattended"),
    ("P09", "allow", "L1", "*",     "payrun.approve",   "payables:*",           None),
    ("P10", "deny",  "L0", "*",     "payrun.approve",   "payables:*",           "approver_is_initiator"),
    ("P11", "deny",  "L0", "person", "pr.approve",      "*",                    "approver_launched_session"),
    ("P12", "allow", "L2", "person", "pr.approve",      "*",                    None),
]


def kind(principal):
    return "agent" if principal.startswith("agent:") else "person"


def human(req):
    """The accountable human behind a request: the person, or the person an agent acts for."""
    return req.get("on_behalf_of") or req["principal"]


def condition(name, req, state):
    if name is None:
        return True
    if name == "within_pinned_range":
        return req.get("range_ok", False)
    if name == "unattended":
        return req.get("unattended", False)
    if name == "approver_is_initiator":
        return state.get(("initiator", req["resource"])) == human(req)
    if name == "approver_launched_session":
        return state.get(("launcher", req["resource"])) == human(req)
    return False


def decide(req, state=None):
    state = state or {}
    hits = [r for r in RULES if r[3] in ("*", kind(req["principal"])) and r[4] == req["action"]
            and fnmatch(req["resource"], r[5]) and condition(r[6], req, state)]
    denies = [r for r in hits if r[1] == "deny"]
    if denies:
        return "deny", denies[0][2], denies[0][0]
    if hits:
        best = sorted(hits, key=lambda r: r[2], reverse=True)[0]  # most autonomous matching level wins among allows
        return "allow", best[2], best[0]
    return "deny", "L0", "default-deny"


TESTS = [  # policies ship with positive and negative cases that run in CI
    ({"principal": "agent:deps:01", "action": "db.delete", "resource": "prod:ledger"}, ("deny", "P01")),
    ({"principal": "agent:importer:7f3a", "on_behalf_of": "divya", "action": "git.push", "resource": "ledgerd:main"}, ("deny", "P02")),
    ({"principal": "agent:importer:7f3a", "on_behalf_of": "divya", "action": "pr.open", "resource": "ledgerd:importers/x.py"}, ("allow", "P05")),
    ({"principal": "agent:docs:9", "action": "pr.open", "resource": "ledgerd:docs/a.md"}, ("allow", "P06")),
    ({"principal": "agent:deps:01", "action": "deps.upgrade", "resource": "ledgerd", "range_ok": True}, ("allow", "P07")),
    ({"principal": "agent:deps:01", "action": "deps.upgrade", "resource": "ledgerd", "range_ok": False}, ("deny", "default-deny")),
    ({"principal": "agent:deps:01", "action": "deps.introduce", "resource": "ledgerd", "unattended": True}, ("deny", "P08")),
    ({"principal": "agent:onboard:3", "on_behalf_of": "sam", "action": "config.write", "resource": "registry:format/C1188"}, ("allow", "P04")),
    ({"principal": "agent:ops:2", "action": "deploy", "resource": "prod:kloop"}, ("allow", "P03")),
    ({"principal": "agent:ops:2", "action": "feature.flip", "resource": "flags:intraday"}, ("deny", "default-deny")),
]


def run_tests():
    failed = 0
    for req, (eff, rule) in TESTS:
        got = decide(req)
        if (got[0], got[2]) != (eff, rule):
            failed += 1
            print("  FAIL", req, "expected", (eff, rule), "got", got)
    return len(TESTS) - failed, len(TESTS)


def desk_events(seed=1302, customers=40, weeks=12):
    """Synthetic payables activity: initiate a pay run in one conversation, approve it in another (or the same)."""
    rng = random.Random(seed)
    ev = []
    for c in range(customers):
        users = [f"C{1100 + c}:u{i}" for i in range(rng.choice([1, 2, 2, 3, 4]))]
        for w in range(weeks):
            run = f"payables:C{1100 + c}:w{w}"
            ini = rng.choice(users)
            via_agent = rng.random() < 0.55
            ev.append({"run": run, "kind": "initiate", "user": ini, "conv": f"cv{c}-{w}-a",
                       "principal": "agent:desk:" + str(c) if via_agent else ini})
            appr = ini if (len(users) == 1 or rng.random() < 0.08) else rng.choice([u for u in users if u != ini])
            same_conv = appr == ini and rng.random() < 0.3
            ev.append({"run": run, "kind": "approve", "user": appr, "conv": f"cv{c}-{w}-{'a' if same_conv else 'b'}",
                       "principal": "agent:desk:" + str(c) if rng.random() < 0.55 else appr,
                       "single_user": len(users) == 1})
    return ev


def sod_scan(ev):
    by_run = {}
    for e in ev:
        by_run.setdefault(e["run"], {})[e["kind"]] = e
    naive = principal_keyed = single = missed = 0
    for run, d in by_run.items():
        i, a = d["initiate"], d["approve"]
        seen = i["conv"] == a["conv"] and i["principal"] == a["principal"]   # what a per-conversation check sees
        naive += seen
        if i["user"] == a["user"]:                                           # what the principal-keyed rule sees
            principal_keyed += 1
            single += a["single_user"]
            missed += (not seen) and (not a["single_user"])
    return len(by_run), naive, principal_keyed, single, missed


def main():
    print(f"Policy {POLICY_VERSION}: {len(RULES)} rules")
    p, n = run_tests()
    print(f"Policy tests: {p}/{n} passed")
    print()
    print("Sample decisions")
    state = {("launcher", "PR#3102"): "divya", ("initiator", "payables:C1092:w3"): "C1092:u1"}
    sample = [
        {"principal": "divya", "action": "pr.approve", "resource": "PR#3102"},
        {"principal": "tom", "action": "pr.approve", "resource": "PR#3102"},
        {"principal": "agent:desk:7", "on_behalf_of": "C1092:u1", "action": "payrun.approve", "resource": "payables:C1092:w3"},
        {"principal": "C1092:u2", "action": "payrun.approve", "resource": "payables:C1092:w3"},
        {"principal": "agent:onboard:3", "on_behalf_of": "sam", "action": "config.write", "resource": "registry:format/C1188"},
    ]
    for r in sample:
        eff, lvl, rid = decide(r, state)
        who = r["principal"] + (f" for {r['on_behalf_of']}" if r.get("on_behalf_of") else "")
        print(f"  {who:<28} {r['action']:<15} {r['resource']:<22} -> {eff:<5} {lvl} ({rid})")
    print()
    runs, naive, keyed, single, missed = sod_scan(desk_events())
    print(f"Segregation of duties on {runs} synthetic pay runs (40 customers x 12 weeks)")
    print(f"  per-conversation check (same chat, same principal) flags: {naive}")
    print(f"  principal-keyed check (same human, any chat, agent or not) flags: {keyed}")
    print(f"    of which customers with a single finance user (needs a second approver or a recorded waiver): {single}")
    print(f"    of which customers with two or more users, missed by the per-conversation check: {missed} of {keyed - single}")


if __name__ == "__main__":
    main()
