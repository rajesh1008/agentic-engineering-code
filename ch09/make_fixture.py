"""Build the fictional Kestrel repositories that Listing 9.1 maps (fixture/). Deterministic; safe to re-run.

fixture/ledgerd/          the monolith (repo layer), as it stood on Monday 1 February 2027
fixture/kestrel-charter/  the company policy layer (Chapter 6), with tool profiles (Chapter 8)
fixture/home/             two engineers' personal layers
Only the files that carry harness controls are created; source files are stubs.
"""
import os, shutil, textwrap

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture")

FILES = {
# ---------------------------------------------------------------- repo layer: ledgerd
"ledgerd/AGENTS.md": """\
# ledgerd: read this first (owner: Anjali Rao; read aloud first Monday of the month)
Map: posting/ matching/ importers/ tasks/ (Celery) api/ ; front end lives in ledger-web.
Precedence: where this file and the code disagree, follow the code and say so in the PR.
Money: see rules/money.md. Migrations: see rules/migrations.md.
Run `make test-fast` before every commit; `make test` before you ask for review.
""",
"ledgerd/glossary.md": "match, adjustment, statement line, posting, credit note. Not-list: pair, matched-up.\n",
"ledgerd/rules/money.md": """\
IRON: money is Decimal pence; never float. enforced-by: lint:no-float-money
IRON: VAT rounds per line, half-up. enforced-by: test:test_vat_rounding
IRON: ICICI bank charges post as an adjustment to 7820 Bank Charges (KES-603).
GOLDEN: prefer money.quantize() over local rounding helpers.
traces-to: ADR-0004, KES-588, KES-603
""",
"ledgerd/rules/migrations.md": """\
IRON: never edit an applied migration. enforced-by: hook:migrations-applied
GOLDEN: one migration per PR; name it after the ticket.
traces-to: Thu 10 Sep 2026 session (0031_vat_rounding)
""",
"ledgerd/rules/matching.md": """\
IRON: re-match writes need an idempotency key run-id:adj:statement-line. enforced-by: test:test_rematch_idempotent
GOLDEN: explain a non-match before changing tolerance.
traces-to: Jan 2026 double-posting, KES-603
""",
"ledgerd/rules/importers.md": "GOLDEN: one importer per bank format; copy importers/revolut_business.py.\ntraces-to: May 2026\n",
"ledgerd/rules/tasks.md": "IRON: Celery tasks must be idempotent and carry request_id. enforced-by: lint:task-request-id\ntraces-to: kestrel-charter rule 3\n",
"ledgerd/skills/add-statement-importer/SKILL.md": "Add a bank statement importer. Steps: copy template, write fixture, run reconciliation subset.\n",
"ledgerd/skills/write-migration/SKILL.md": "Write a Django migration. Check MIGRATIONS_APPLIED.txt first.\n",
"ledgerd/skills/investigate-rematch/SKILL.md": "Investigate a re-match. Preview first; never apply from a coding session.\n",
"ledgerd/skills/change-money-path/SKILL.md": "Change code on a money path. Two approvals. Run the reconciliation suite.\n",
"ledgerd/skills/django-upgrade-step/SKILL.md": "One Django 4.2 deprecation per session; phases in PROGRESS.md.\n",
"ledgerd/skills/session-handoff/SKILL.md": "Write HANDOFF.md: branch, last commit, files, decisions with names, next step.\n",
"ledgerd/skills/reproduce-disputed-balance/SKILL.md": "Rebuild a disputed balance from statement lines.\n",
"ledgerd/skills/start-ticket/SKILL.md": "Create work/KES-nnn/ with feature_list.json and PROGRESS.md.\n",
"ledgerd/docs/adr/ADR-0004-money-is-decimal-pence.md": "Status: accepted, Nov 2025.\n",
"ledgerd/docs/adr/ADR-0007-remittance-groups.md": "Status: accepted, Dec 2026.\n",
"ledgerd/.github/pull_request_template.md": """\
## Evidence
- What changed and why:
- How I verified it (commands and results):
- What I am least sure about:
- Rules or ADRs touched:
- Follow-ups:
""",
"ledgerd/.pre-commit-config.yaml": """\
repos:
  - hooks:
      - id: ruff            # 3 s
      - id: migrations-applied   # refuses edits to files in MIGRATIONS_APPLIED.txt
      - id: no-float-money       # custom lint, 2 s
""",
"ledgerd/.github/workflows/ci.yml": """\
jobs:
  lint:            {run: "ruff check . && python tools/lint_no_float_money.py && python tools/lint_task_request_id.py"}
  unit:            {run: "make test"}            # 38 min, ~6% flaky
  reconciliation:  {run: "make reconcile-suite"} # 1,140 anonymised statements
  charter-audit:   {run: "python tools/audit_charter.py"}
  tool-eval:       {run: "python tools/tool_eval.py --profile support"}
""",
"ledgerd/.agent/settings.json": """\
{"permissions": {"deny": ["Bash(git push --force*)", "Read(.env*)", "Edit(posting/migrations/*)"],
                 "ask": ["Bash(pip install*)"]},
 "hooks": {"SessionStart": ["python tools/bearings.py", "python tools/compile_skill.py"],
           "PreCompact": ["python tools/reassert_money_rules.py"],
           "Stop": ["python tools/check_handoff.py"]},
 "compaction_threshold": 0.60}
""",
"ledgerd/.agent/mcp.json": '{"servers": {"tracker": {"profile": "coding"}, "db-explorer": {"tools": ["describe_table", "migration_status"], "on_request": true}}}\n',
"ledgerd/MIGRATIONS_APPLIED.txt": "posting/migrations/0031_vat_rounding.py\nposting/migrations/0047_remittance_group.py\n",
"ledgerd/tools/lint_no_float_money.py": "# AST lint: float() or float literals on money paths; message says use money.quantize()\n",
"ledgerd/tools/lint_task_request_id.py": "# AST lint: every @shared_task takes request_id\n",
"ledgerd/tools/audit_charter.py": "# CI: rules compile, pointers resolve, IRON rules name an enforcer\n",
"ledgerd/tools/check_handoff.py": "# Stop hook: no session ends 'done' without a commit and HANDOFF.md\n",
"ledgerd/tools/bearings.py": "# SessionStart hook: branch, last commit, work/ folder, failing tests (~1,900 tokens)\n",
"ledgerd/tools/compile_skill.py": "# SessionStart hook: compiles skills; fails on dead paths\n",
"ledgerd/tools/reassert_money_rules.py": "# PreCompact hook: re-asserts rules/money.md after compaction\n",
"ledgerd/tools/tool_eval.py": "# CI: 80-question tool-selection eval (Chapter 8)\n",
"ledgerd/tests/test_vat_rounding.py": "# unit test\n",
"ledgerd/tests/test_rematch_idempotent.py": "# unit test\n",
"ledgerd/tests/reconciliation/README.md": "1,140 anonymised statements; owner Priyanka.\n",
"ledgerd/work/KES-640/feature_list.json": '[{"id": 1, "desc": "credit-note import handles negative VAT", "passes": false}]\n',
"ledgerd/work/KES-640/PROGRESS.md": "Session 2: parser done; VAT sign open.\n",
"ledgerd/ops/weekly_drift_report.md": "Weekly: matching/ function sizes, duplicate money helpers, rules never fired. (inferential, read by Anjali)\n",
"ledgerd/ops/escaped_defects.csv": "month,agent_prs,escaped\n2026-12,118,2\n2027-01,131,3\n",
"ledgerd/matching/engine.py": "# 2016-era; rematch_customer() is 412 lines\n",
"ledgerd/posting/money.py": "# quantize(), vat_line()\n",
# ---------------------------------------------------------------- policy layer
"kestrel-charter/company-rules.md": """\
LOCKED 1: no secrets in prompts, tool output or logs.
LOCKED 2: new dependencies need two approvals; private-index packages pinned.
LOCKED 3: every service logs request_id.
4: every repo declares owner, money_paths, deploy_target, oncall_rotation.
5: agents never merge.
version: 1.3.0
""",
"kestrel-charter/profiles/support.yaml": "tools: 11\nscopes: [ledger:read]\n",
"kestrel-charter/profiles/operator.yaml": "tools: 7\nscopes: [ledger:read, ledger:rematch]\napproval: person\n",
"kestrel-charter/profiles/coding.yaml": "tools: [tracker-trimmed, describe_table, migration_status]\n",
"kestrel-charter/gateway/pins.yaml": "external: pinned; definition snapshots; changed tools blocked until reviewed\n",
"kestrel-charter/tool-safety-matrix.csv": "tool,reads,writes,idempotent,scope,approval\n",
"kestrel-charter/branch-protection.yaml": "ledgerd: {required_checks: [lint, unit, reconciliation, charter-audit], approvals: 1, money_paths_approvals: 2}\n",
# ---------------------------------------------------------------- personal layer
"home/divya/.agent/AGENTS.local.md": "Prefer pytest -x. Use the start-ticket skill.\n",
"home/rahul/.agent/settings.json": '{"defaultMode": "bypassPermissions"}\n',
}

# The changes agreed at steering on Friday 5 February 2027 ("What Kestrel changed"): python3 make_fixture.py --after
AFTER = {
"ledgerd/rules/money.md": FILES["ledgerd/rules/money.md"].replace(
    "7820 Bank Charges (KES-603).", "7820 Bank Charges (KES-603). enforced-by: test:test_icici_charge"),
"ledgerd/tests/test_icici_charge.py": "# unit test: ICICI shortfall posts to 7820\n",
"ledgerd/.pre-commit-config.yaml": FILES["ledgerd/.pre-commit-config.yaml"] + "      - id: task-request-id     # custom lint, 1 s\n",
"ledgerd/.agent/settings.json": FILES["ledgerd/.agent/settings.json"].replace(
    '"Stop": ["python tools/check_handoff.py"]}', '"Stop": ["python tools/check_handoff.py"],\n           "PostEdit": ["python tools/reconcile_diff.py --sample 40"]}'),
"ledgerd/tools/reconcile_diff.py": "# sensor: re-run 40 sampled statements and print every balance that moved (about 90 s)\n",
"kestrel-charter/managed-settings.json": '{"disableBypassPermissionsMode": true}\n',
"kestrel-charter/incident-rule.md": "6: an agent-caused posting error freezes agent writes on that path; post-mortem within 5 working days.\n",
}

def build(after=False):
    if os.path.exists(ROOT):
        shutil.rmtree(ROOT)
    files = dict(FILES, **(AFTER if after else {}))
    for rel, text in files.items():
        p = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(textwrap.dedent(text))
    return len(files)

if __name__ == "__main__":
    import sys
    after = "--after" in sys.argv
    print(f"wrote {build(after)} files under fixture/" + (" (after the February changes)" if after else ""))
