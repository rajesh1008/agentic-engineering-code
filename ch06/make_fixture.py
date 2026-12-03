"""Builds the miniature Kestrel repository (kestrel_repo/) that the Chapter 6 scripts read, and the November 2026
root AGENTS.md (charter_nov/AGENTS.md), a synthetic 900-line file with the kinds of lines that accumulate when
nobody deletes anything. Seeded, so you get the book's file exactly. Stdlib only.

Usage: python3 make_fixture.py
"""
import os, random, shutil

R = random.Random(6)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "kestrel_repo")

FILES = {
    "requirements.txt": "Django==3.2.25\ncelery==5.3.6\npsycopg2-binary==2.9.9\nrequests==2.32.3\npython-dateutil==2.9.0\n"
                        "ruff==0.7.4\npytest==8.3.3\npytest-django==4.9.0\nopenpyxl==3.1.5\n",
    "Makefile": "test-fast:\n\tpytest -q -m 'not slow'\ntest:\n\tpytest -q\nlint:\n\truff check ledgerd\n"
                "typecheck:\n\tmypy ledgerd/posting ledgerd/matching\nmigrate-check:\n\tpython scripts/check_migrations.py\n",
    "MIGRATIONS_APPLIED.txt": "".join(f"ledgerd/posting/migrations/{n:04d}_m.py\n" for n in range(1, 35)),
    "ledgerd/money.py": "from decimal import Decimal, ROUND_HALF_UP\n\ndef quantize(x):\n    return Decimal(x).quantize(Decimal('0.01'), ROUND_HALF_UP)\n",
    "ledgerd/posting/models.py": "", "ledgerd/posting/services.py": "", "ledgerd/posting/migrations/0034_m.py": "",
    "ledgerd/matching/engine.py": "", "ledgerd/matching/tolerances.py": "", "ledgerd/matching/rematch.py": "",
    "ledgerd/importers/registry.py": "", "ledgerd/importers/hsbc_2026_07.py": "", "ledgerd/importers/lloyds_2025.py": "",
    "ledgerd/importers/revolut_business.py": "", "ledgerd/importers/barclays_csv.py": "",
    "ledgerd/tasks/celery_app.py": "", "ledgerd/api/views.py": "",
    "tests/importers/test_hsbc_2026_07.py": "", "tests/importers/test_lloyds_2025.py": "",
    "tests/importers/test_revolut_business.py": "", "tests/posting/test_services.py": "",
    "tests/matching/test_engine.py": "", "scripts/check_migrations.py": "",
    "docs/adr/0004-pence-not-floats.md": "# ADR-0004: Money is Decimal pence\n## Status\nAccepted (2025-11-10). Supersedes ADR-0002 (kmoney).\n",
    "docs/adr/0002-kmoney.md": "# ADR-0002: Use kmoney for currency\n## Status\nSuperseded by ADR-0004.\n",
    "docs/runbooks/onboard-statement-format.md": "",
}

# Lines that were true when written. (text, still_true)
REAL = [
    "- Run `make test-fast` before every commit; `make test` runs in CI.",
    "- Never comment out a test. Delete it or fix it, and say which in the PR.",
    "- Never edit a file listed in `MIGRATIONS_APPLIED.txt`; write a new migration.",
    "- Money amounts are Decimal; round once per line with `money.quantize()` from `ledgerd/money.py`.",
    "- Posted journal lines are immutable. Corrections are new adjustment lines.",
    "- `ledgerd/matching/tolerances.py` changes only with a ticket that names the tolerance and the new value.",
    "- Importers: one module per format version under `ledgerd/importers/`; never rename a registry key.",
    "- Known flaky: `test_rematch_tolerance`. Re-run once before investigating.",
    "- Agent PRs on `ledgerd/matching/` and `ledgerd/posting/` need two approvals.",
    "- Fill in the PR template's Contract field and \"least sure about\".",
    "- Use `ruff` for lint; `make lint` runs it.",
    "- Type-check posting and matching with `make typecheck` before asking for review.",
    "- Celery tasks must be safe to retry: derive an idempotency key from the business key, not the task id.",
    "- A match is the engine's pairing of a statement line to an invoice; matched is the customer-visible status. Do not mix them.",
]
STALE = [  # once true, now false (removed library, moved paths, renamed targets)
    "- For currency arithmetic use `kmoney.Amount`; it handles VAT rounding for you. Example: `kmoney.Amount('12.50').vat()`.",
    "- Run `make quick` for the fast suite.",
    "- Statement fixtures live in `tests/fixtures/statements/`.",
    "- The importer registry is `ledgerd/importers/__init__.py`; add new formats to `FORMATS`.",
    "- Format onboarding steps are in `docs/importers/ONBOARDING.md`.",
    "- Use `black` to format; CI rejects unformatted files.",
    "- Deploys go out from `deploy/heroku.yml`.",
    "- Lloyds files go through `ledgerd/importers/lloyds.py`.",
    "- Before touching matching, read `docs/matching/README.md`.",
]
ASPIRATIONAL = [
    "- Every importer has a test under `tests/importers/`.",
    "- We keep functions under 30 lines.",
    "- All views have integration tests.",
]
VAGUE = [
    "- Be careful with migrations.", "- Try to keep things clean.", "- Write good tests where possible.",
    "- Be careful with money.", "- Follow best practices for Django.", "- Think about performance.",
    "- Make sure the code is readable.", "- Be careful when touching matching.",
]
STRUCTURE = [  # describes what the code already shows
    "- `{d}` contains the {w} code.", "- The `{d}` directory holds {w} modules.", "- `{d}` is where {w} lives.",
]
DIRS = [("ledgerd/posting/", "posting"), ("ledgerd/matching/", "matching"), ("ledgerd/importers/", "importer"),
        ("ledgerd/tasks/", "Celery"), ("ledgerd/api/", "API"), ("tests/", "test"), ("scripts/", "script")]
FRONTEND = ["- In `ledger-web`, use the `useLedgerQuery` hook for data fetching.",
            "- React components in ledger-web use CSS modules, not styled-components.",
            "- ledger-web: run `npm run storybook` to check a component."]
HISTORY = ["- Note ({m} 2025): {e} broke because of {c}; fixed in KES-{n}.",
           "- Context: in {m} 2025 we had an incident with {c}. See KES-{n}."]
CAUSES = ["a renamed registry key", "float rounding", "a Celery retry", "a timezone in a statement date",
          "a duplicated webhook", "an unpinned dependency", "a slow query in rematch"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PROSE = [
    "This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.",
    "Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.",
    "We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.",
    "See the wiki page on the matching engine for the background, which is long but worth reading at least once.",
    "This is important. Please read it twice, especially if you are new to the codebase or to finance software.",
    "(Added after a review comment on a pull request that nearly went out with the wrong behaviour.)",
    "The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.",
    "If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.",
    "Tom has more history on this than anyone; check with him before changing anything in this area.",
    "There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.",
]
SECTIONS = ["Overview", "Setup", "Testing", "Money", "Matching", "Importers", "Celery", "API", "Front end",
            "Migrations", "Reviews", "History", "Misc"]

def write_repo():
    if os.path.exists(REPO):
        shutil.rmtree(REPO)
    for p, body in FILES.items():
        full = os.path.join(REPO, p); os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w").write(body)

def charter():
    out = ["# AGENTS.md for ledgerd", "", "Read all of this before starting.", ""]
    pool = []
    pool += [(s, "real") for s in REAL] * 2          # the good lines, some duplicated over time
    pool += [(s, "stale") for s in STALE] * 2
    pool += [(s, "asp") for s in ASPIRATIONAL] * 2
    pool += [(s, "vague") for s in VAGUE] * 3
    pool += [(R.choice(STRUCTURE).format(d=d, w=w), "struct") for d, w in DIRS for _ in range(4)]
    pool += [(s, "fe") for s in FRONTEND] * 4
    pool += [(R.choice(HISTORY).format(m=R.choice(MONTHS), e=R.choice(["import", "rematch", "posting", "a nightly job"]),
              c=R.choice(CAUSES), n=R.randint(100, 560)), "hist") for _ in range(173)]
    R.shuffle(pool)
    per = len(pool) // len(SECTIONS) + 1
    for i, sec in enumerate(SECTIONS):
        out += [f"## {sec}", ""]
        for line, _ in pool[i * per:(i + 1) * per]:
            out.append(line)
            for _ in range(R.choice([0, 1, 1, 2, 3])):  # explanatory prose people add under a rule
                out.append("  " + R.choice(PROSE))
            if R.random() < 0.6:
                out.append("")
        out.append("")
    os.makedirs(os.path.join(HERE, "charter_nov"), exist_ok=True)
    open(os.path.join(HERE, "charter_nov", "AGENTS.md"), "w").write("\n".join(out) + "\n")
    return len(out)

if __name__ == "__main__":
    write_repo(); n = charter()
    print(f"wrote kestrel_repo/ ({len(FILES)} files) and charter_nov/AGENTS.md ({n} lines)")
