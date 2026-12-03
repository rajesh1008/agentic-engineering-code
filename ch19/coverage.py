"""Listing 19.5: score what the repo claims about how work happens against two questions: is there an instruction
the agent reads, and is there a gate that enforces it? After Johnson, Harness Engineering, Ch 58 ("Coverage and
imitation surfaces"). Claims and their states are Kestrel's (fictional), 12 Oct 2028 and after the 13 Oct steering.
Run: python3 coverage.py"""

CLAIMS = [  # claim, instruction (where the agent reads it), gate on 12 Oct, gate after 23 Oct
    ("Money is Decimal pence", "rules/money.md (IRON)", "KL007 lint + DB grant", "KL007 lint + DB grant"),
    ("No edits to applied migrations", "rules/migrations.md", "pre-commit: MIGRATIONS_APPLIED.txt", "pre-commit: MIGRATIONS_APPLIED.txt"),
    ("request_id in every Celery task log", "kestrel-charter (locked)", "lint_task_request_id in CI", "lint_task_request_id in CI"),
    ("PRs carry the evidence template", "skills/start-ticket", "PR template check", "PR template check"),
    ("Interrupts go on the ticket, never chat", "skills/session-handoff", "kflow interrupt API is the only route", "kflow interrupt API is the only route"),
    ("Dependencies come only from the mirror (72 h)", "kestrel-charter (locked)", None, "egress + pip config in sandbox image; dependency-change gate"),
    ("Every importer ships a reconciliation fixture", "rules/importers.md", None, "reconciliation_touched_parsers attestation"),
    ("Shared importer helpers change only with a reviewer", None, None, "shared-surface gate (merge_shared is gated)"),
    ("Every external call carries a timeout", None, None, "kflow http client: 120 s default, no override"),
    ("Unattended sessions run in the sandbox", None, None, "runner sandbox attestation, fail closed"),
    ("Cancel is refused after the pivot", None, "ledgerd onboarding state machine", "ledgerd onboarding state machine"),
    ("Docs loop publishes to preview only", "docs-loop spec", None, None),
]


def kind(instr, gate):
    if instr and gate: return "governed"
    if instr: return "aspirational"
    if gate: return "unexplained"
    return "IMITATION"


def run(col, label, add_instructions=()):
    print(f"== {label}")
    counts = {}
    for claim, instr, g0, g1 in CLAIMS:
        gate = g0 if col == 0 else g1
        if claim in add_instructions:
            instr = instr or add_instructions[claim]
        k = kind(instr, gate)
        counts[k] = counts.get(k, 0) + 1
        print(f"  {k:<13} {claim}")
    score = round(100 * counts.get("governed", 0) / len(CLAIMS))
    print("  " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f"   coverage {score}/100\n")


if __name__ == "__main__":
    run(0, "12 October 2028 (the morning after the shadow night)")
    run(1, "23 October 2028 (first lights-on night)", add_instructions={
        "Shared importer helpers change only with a reviewer": "rules/importers.md",
        "Every external call carries a timeout": "rules/tasks.md",
        "Unattended sessions run in the sandbox": "factory/README.md",
        "Cancel is refused after the pivot": "rules/onboarding.md"})
