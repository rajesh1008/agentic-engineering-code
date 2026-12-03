"""Listing 30.3: the whole system on one page, checked, and a Monday plan for a team starting where Kestrel started.

Part 1 is the inventory Meera gave the board in November 2031: every component of Kestrel's delivery system, by
layer, with an owner, the chapter that built it, what watches it, and what it deliberately does not do. The checks
are the ones the page exists for: every component has an owner, something outside it that watches it, and a stated
refusal; no person owns so much that losing them stops the system.
Part 2 orders the practices the book built by their prerequisites (Kahn's algorithm, Kestrel's order breaking ties)
and prints the first steps for a team, given what it already has.
Kestrel Ledger is an illustrative case. Standard library only.
"""
from collections import Counter

SYSTEM = [  # (layer, component, owner, chapters, watched by, does not)
    ("Intent", "contracts + spec (examples, invariants)", "sam", "4, 10, 29", "contract lint; reopen rate", "start work without a signed outcome and signal"),
    ("Charter", "kestrel-charter 3.10 (7 iron laws, rules, 7+ skills)", "anjali", "5, 6, 28", "audit_charter.py; never-loaded report", "hold history; that lives in ADRs and the trail"),
    ("Harness", "session harness: sandbox, hooks, handoff", "anjali", "2, 7, 9, 12, 13", "test_harness.py; ablation each model change", "trust the model to remember a rule"),
    ("Harness", "MCP gateway and tool profiles", "rahul", "8", "per-profile call log", "give any agent the whole menu"),
    ("Gates", "CI: tests, KL007, fitness, dependency gate", "tom", "11, 27", "gate self-tests; escaped-defect review", "merge anything; gates refuse, people approve"),
    ("Loops", "deps loop, cleanup loop (kbg)", "rahul", "15, 16, 21, 25", "nightly digest; dead letter", "introduce a dependency or touch a money path alone"),
    ("Orchestration", "kflow: dispatch, limits, sagas, factory", "rahul", "17, 18, 19, 29", "scorecard replay; lights-out.yaml", "run unattended without a complete lights-out file"),
    ("Orchestration", "effect store (business keys)", "rahul", "7, 23", "duplicate-effect monitor", "let a model mint an idempotency key"),
    ("Evaluation", "replay evals, reviewer agent", "priyanka", "13, 20", "held-out tickets; judge calibration", "accept a vendor benchmark as evidence"),
    ("Observation", "traces, SLOs, usage ledger", "anjali", "22, 26", "burn-rate pages; monthly cost review", "sample away the trace of a money change"),
    ("Governance", "kgate policy + hash-chained trail", "rahul", "28", "policy tests in CI; daily anchor", "let an agent write its own trail row"),
    ("Governance", "authority map, governance review", "meera", "28", "the bank's annual audit", "delegate a decision class nobody signed"),
    ("People", "ladder, rotation, interview loop", "meera", "29", "", "count merges as performance"),
    ("Product agents", "support agent, dispute desk, onboarding", "sam", "8, 14, 18", "desk SLO; resolved-without-person share", "send money or a reply without a person"),
]


def check(system, max_owned=4):
    issues = []
    for layer, comp, owner, chs, watched, does_not in system:
        if not owner:
            issues.append(f"no owner: {comp}")
        if not watched:
            issues.append(f"nothing watches it: {comp}")
        if not does_not:
            issues.append(f"no stated refusal: {comp}")
    for who, n in Counter(s[2] for s in system).items():
        if n > max_owned:
            issues.append(f"key person: {who} owns {n} of {len(system)} components")
    return issues


def page(system):
    out, last = [], None
    for layer, comp, owner, chs, watched, does_not in system:
        head = f"{layer:<15}" if layer != last else " " * 15
        out.append(f"{head}{comp:<54}{owner:<9}Ch {chs}")
        last = layer
    return out


# ------------------------------------------------------------------------------- part 2: Monday
PRACTICES = [  # (practice, prerequisites), in the order Kestrel learned them
    ("name a harness owner", []),
    ("one-page working contract", []),
    ("short root charter + path rules", ["name a harness owner"]),
    ("sandbox, secrets out, egress allowlist", []),
    ("gates that refuse the top review comment", ["short root charter + path rules"]),
    ("intent contracts with falsifiable criteria", ["one-page working contract"]),
    ("idempotency keys on every effect", []),
    ("traces with usage attributes", ["name a harness owner"]),
    ("replay eval on your own tickets", ["intent contracts with falsifiable criteria"]),
    ("bounded loop: turns, time, money", ["sandbox, secrets out, egress allowlist", "gates that refuse the top review comment"]),
    ("nightly loop with a written spec", ["bounded loop: turns, time, money", "idempotency keys on every effect"]),
    ("policy as code + audit trail", ["gates that refuse the top review comment", "name a harness owner"]),
    ("usage ledger + budgets", ["traces with usage attributes"]),
    ("durable orchestrator", ["nightly loop with a written spec", "traces with usage attributes"]),
    ("personal limits from the trail", ["policy as code + audit trail"]),
    ("unattended line (factory)", ["durable orchestrator", "replay eval on your own tickets", "policy as code + audit trail"]),
    ("ladder by competencies", ["personal limits from the trail"]),
]


def monday(have, n=5, practices=PRACTICES):
    done, order = set(have), []
    rank = {p: i for i, (p, _) in enumerate(practices)}
    pending = {p: set(req) for p, req in practices if p not in done}
    while pending and len(order) < n:
        ready = sorted((p for p, req in pending.items() if req <= done), key=rank.get)
        if not ready:
            raise ValueError("cycle in prerequisites")
        p = ready[0]
        order.append((p, sorted(set(dict(practices)[p]) & set(have))))
        done.add(p)
        del pending[p]
    return order


def main():
    print("Kestrel Ledger: how we build software (board, Thursday 27 November 2031)")
    print("\n".join(page(SYSTEM)))
    issues = check(SYSTEM)
    print(f"\nchecks: {len(SYSTEM)} components, {len(issues)} issues")
    for i in issues:
        print("  -", i)
    teams = {"Kestrel, March 2026 (CI only)": [],
             "a team with agents in CI, a sandbox and traces": ["sandbox, secrets out, egress allowlist",
                                                               "traces with usage attributes", "name a harness owner"]}
    for team, have in teams.items():
        print(f"\nMonday plan for {team}:")
        for k, (p, _) in enumerate(monday(have), 1):
            print(f"  {k}. {p}")


if __name__ == "__main__":
    main()
