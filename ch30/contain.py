"""Listing 30.2: containment, not completeness. Five years of Kestrel's incidents, what caught each one, and a
contradiction check for the rule set (Johnson's 'contain' and 'de-contradict', Epilogue).

Part 1 reads the incident register Anjali kept from 2026 (one row per incident in Chapters 1-30): what happened,
whether a written rule already covered it (none / missed: it existed but did not reach / wrong: the rule caused it /
bypassed: a person or setting let it through), what caught it (a gate enforcing a rule, a sensor outside the rules,
a person, or an outsider), and when the catch was promoted into a rule, branch or sensor.
Part 2 checks a rule set for contradictions: two rules on the same subject whose scopes overlap and whose directives
differ. A charter with a contradiction lets the agent pick whichever rule suits it.
Kestrel Ledger is an illustrative case; dates follow the book's case bible. Standard library only.
"""
from collections import Counter
from datetime import date
from fnmatch import fnmatch
from statistics import median

D = date.fromisoformat
REGISTER = [  # (chapter, date, what, rule state, caught by, catcher kind, promoted on, promoted to)
    (1, "2026-01-30", "bulk re-match tool double-posts 212 adjustments", "none", "month-end close, by hand", "person", "2026-12-11", "effect records with idempotency keys"),
    (5, "2026-09-10", "long session edits an applied migration", "none", "Tom, in the session", "person", "2026-10-05", "pre-commit refuses MIGRATIONS_APPLIED files"),
    (6, "2026-11-17", "agent re-adds retired kmoney because AGENTS.md said to", "wrong", "reconciliation suite, 1p on 3 statements", "sensor", "2026-12-04", "audit_charter.py in CI"),
    (7, "2026-12-07", "Monday rebuild of Friday's work, two migration leaves", "none", "CI migration graph check", "gate", "2026-12-11", "work/ folder and handoff stop hook"),
    (8, "2027-01-14", "support agent unmatches and rematches on staging", "none", "staging replay of 40 questions", "sensor", "2027-01-25", "per-agent tool profiles"),
    (11, "2027-03-11", "PR #1488 writes Adjustment.objects.create", "missed", "Tom's review, fifteenth time", "person", "2027-03-17", "KL007 v2"),
    (12, "2027-05-03", "README injection sends a staging token out", "bypassed", "Divya reading the summary", "person", "2027-05-10", "OS sandbox, secrets out of workspace"),
    (13, "2027-07-06", "stripped run writes adjustments in settlement/", "missed", "database grant refused in CI", "gate", "2027-07-12", "test_harness.py, money rule scope"),
    (14, "2027-10-14", "dispute desk: 13 of 30 replies usable", "none", "replay of 30 September disputes", "sensor", "2027-10-18", "one principal, dispute record"),
    (15, "2027-11-24", "headless run loops 398 tool calls, GBP 87", "none", "CI job timeout", "gate", "2027-11-29", "kloop bounds"),
    (16, "2028-01-11", "deps loop opens 37 PRs that conflict", "none", "Tom counting PRs at 07:40", "person", "2028-01-14", "loop spec v1"),
    (17, "2028-04-07", "five agents on reporting/: 11 of 23 PRs conflict", "missed", "Priyanka finds unconverted reports", "sensor", "2028-04-13", "two phases, durable kbg, budgets"),
    (18, "2028-05-18", "runbook rerun doubles a feed and a balance", "wrong", "Priyanka's 10:20 reconciliation", "sensor", "2028-06-12", "saga, effect keys, state machine"),
    (19, "2028-10-12", "shadow night: 41 lines with swapped dates", "missed", "06:00 shadow reconciliation", "sensor", "2028-10-13", "lights-out.yaml, sandbox mandatory"),
    (21, "2029-05-14", "tidy consolidation pays suppliers twice", "missed", "a customer's finance director", "outsider", "2029-05-28", "bank-detail hold, claims check"),
    (22, "2029-06-28", "one timestamp kills the prompt cache; desk slow", "none", "operators timing agents", "person", "2029-07-16", "span attributes, working-time SLO"),
    (23, "2029-11-13", "vendor degrades; retries stampede", "none", "operators and the status page", "person", "2029-11-28", "one retry layer at kgate"),
    (24, "2030-02-14", "intraday pilot leaves 14 lines unmatched", "none", "the pilot customer's call", "outsider", "2030-02-25", "recon of match_statement, branch span"),
    (25, "2030-04-08", "Django four years out of support", "missed", "a bank's questionnaire", "outsider", "2030-04-12", "runtime in the loop's work source"),
    (26, "2030-08-08", "model invoice passes the cloud bill", "none", "the invoice", "outsider", "2030-08-23", "usage ledger, budgets"),
    (27, "2030-12-03", "deps loop swaps in an invented package", "bypassed", "egress denial digest", "sensor", "2030-12-09", "new-dependency gate"),
    (28, "2031-02-28", "audit: factory sample lapsed, key person", "none", "the bank's auditors", "outsider", "2031-03-14", "authority map, rotation"),
    (29, "2031-04-02", "fast approvals past three agents", "none", "Divya reading her own trail", "sensor", "2031-04-28", "kflow holds past a limit"),
    (30, "2031-11-04", "float arithmetic in matching/charges.py", "missed", "spec invariant I-2", "sensor", "2031-11-07", "money-quantize scope widened"),
]


def summary(reg=REGISTER):
    kinds = Counter(r[5] for r in reg)
    states = Counter(r[3] for r in reg)
    outside = sum(1 for r in reg if r[5] != "gate")
    lag = {}
    for r in reg:
        lag.setdefault(D(r[1]).year, []).append((D(r[6]) - D(r[1])).days)
    return kinds, states, outside, {y: (len(v), median(v)) for y, v in sorted(lag.items())}


# ------------------------------------------------------------------------------- part 2: de-contradict
RULES_NOV_2031 = [  # (id, scope, subject, directive) as they would stand after the retro widened money-quantize
    ("org:money-two-approvals", "ledgerd:matching/**|ledgerd:posting/**", "approvals.money", "two, one from path owner"),
    ("repo:money-quantize", "ledgerd:posting/**|ledgerd:matching/**", "money.arithmetic", "Decimal pence, quantise once at invoice total"),
    ("repo:matching-tolerance", "ledgerd:matching/engine.py", "money.arithmetic", "compare tolerance in float, round after"),
    ("repo:importers-dates", "ledgerd:importers/**", "dates.order", "ISO first, then the bank's declared order"),
    ("skill:add-statement-importer", "ledgerd:importers/**", "dates.order", "ISO first, then the bank's declared order"),
    ("repo:tests-command", "ledgerd:*", "tests.command", "make test-fast"),
    ("people:c07-local", "ledgerd:*", "tests.command", "pytest -x -q"),
    ("org:deps-introduce", "*", "deps.new", "new-dependency gate; loops never introduce"),
]


def overlaps(a, b):
    for x in a.split("|"):
        for y in b.split("|"):
            if x == "*" or y == "*" or fnmatch(x, y) or fnmatch(y, x):
                return True
    return False


def contradictions(rules):
    found = []
    for i, a in enumerate(rules):
        for b in rules[i + 1:]:
            if a[2] == b[2] and overlaps(a[1], b[1]) and a[3] != b[3]:
                found.append((a[0], b[0], a[2]))
    return found


def main():
    kinds, states, outside, lag = summary()
    n = len(REGISTER)
    print(f"Incident register 2026-2031: {n} incidents")
    print("  caught by:   " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()))
    print("  rule state:  " + ", ".join(f"{k} {v}" for k, v in states.most_common()))
    print(f"  caught outside the rule set (sensor, person, outsider): {outside} of {n}")
    print(f"  a written rule existed but did not stop it (missed, wrong, bypassed): {n - states['none']} of {n}")
    print("  days from incident to promotion, median by year:")
    for y, (c, m) in lag.items():
        print(f"    {y}: {c} incidents, median {m:g} days")
    print("\nContradiction check, ledgerd rule set after the KES-3307 retro:")
    found = contradictions(RULES_NOV_2031)
    for a, b, subj in found:
        print(f"  CONFLICT {subj}: {a} vs {b}")
    print(f"  {len(found)} contradictions in {len(RULES_NOV_2031)} rules; reconcile or retire before the release")


if __name__ == "__main__":
    main()
