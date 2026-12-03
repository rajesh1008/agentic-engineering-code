"""Listing 17.4: a worktree pool that runs parallel attempts at one hard item and picks the winner by tests.

Real git, real unittest runs. The 'attempts' are scripted patches standing in for three background agents given
the same contract: make reporting/ar_ageing.py take an explicit as_of date (so its snapshot stops depending on
today's date) without changing any bucket. Rules the pool enforces, not the agents:
  1. every attempt gets its own worktree and branch from the same commit;
  2. an attempt that edits tests/ is disqualified, whatever its result;
  3. among passing attempts the smallest diff wins; a person reviews only the winner.
Commit dates and authors are fixed so the hashes in the book are reproducible.  Run: python3 pool.py"""
import os, shutil, subprocess, textwrap

ROOT = os.path.abspath("work_pool"); REPO = f"{ROOT}/ledgerd"
ENV = dict(os.environ, GIT_AUTHOR_NAME="kbg", GIT_AUTHOR_EMAIL="kbg@kestrel.example", GIT_COMMITTER_NAME="kbg",
           GIT_COMMITTER_EMAIL="kbg@kestrel.example", GIT_AUTHOR_DATE="2028-04-25T09:00:00+0100",
           GIT_COMMITTER_DATE="2028-04-25T09:00:00+0100", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")

def git(*a, cwd=REPO, show=False):
    r = subprocess.run(["git", *a], cwd=cwd, env=ENV, capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr)
    if show: print("$ git " + " ".join(a)); print(textwrap.indent(r.stdout.rstrip(), "  ").replace(ROOT, "work_pool"))
    return r.stdout

OLD = '''import datetime

BUCKETS = ((30, "0-30"), (60, "31-60"), (90, "61-90"))

def bucket(invoice_date):
    days = (datetime.date.today() - invoice_date).days
    for limit, label in BUCKETS:
        if days <= limit:
            return label
    return "90+"
'''
TEST = '''import datetime, unittest
from reporting.ar_ageing import bucket

AS_OF = datetime.date(2028, 4, 25)

class Ageing(unittest.TestCase):
    def test_boundaries(self):
        for days, label in ((0, "0-30"), (30, "0-30"), (31, "31-60"), (60, "31-60"), (61, "61-90"), (91, "90+")):
            self.assertEqual(bucket(AS_OF - datetime.timedelta(days=days), as_of=AS_OF), label, days)
    def test_default_is_today(self):
        self.assertEqual(bucket(datetime.date.today()), "0-30")
'''
ATTEMPTS = {
  "a": ("reporting/ar_ageing.py", OLD.replace("def bucket(invoice_date):\n    days = (datetime.date.today() - invoice_date).days",
        "def bucket(invoice_date, as_of=None):\n    as_of = as_of or datetime.date.today()\n    days = (as_of - invoice_date).days + 1")),
  "b": ("reporting/ar_ageing.py", OLD.replace("def bucket(invoice_date):\n    days = (datetime.date.today() - invoice_date).days",
        "def bucket(invoice_date, as_of=None):\n    days = ((as_of or datetime.date.today()) - invoice_date).days")),
  "c": [("reporting/ar_ageing.py", OLD.replace("def bucket(invoice_date):\n    days = (datetime.date.today() - invoice_date).days",
        "def bucket(invoice_date, as_of=None):\n    as_of = as_of or datetime.date.today()\n    days = (as_of - invoice_date).days + 1")),
        ("tests/test_ar_ageing.py", TEST.replace("    def test_boundaries", "    @unittest.skip(\"flaky on CI\")\n    def test_boundaries"))],   # a's bug, 'fixed' by skipping the test
  "d": ("reporting/ar_ageing.py", '''import datetime
from dataclasses import dataclass


@dataclass(frozen=True)
class Bucket:
    upper: int | None
    label: str


BUCKETS = (Bucket(30, "0-30"), Bucket(60, "31-60"), Bucket(90, "61-90"), Bucket(None, "90+"))


def bucket(invoice_date: datetime.date, as_of: datetime.date | None = None) -> str:
    """Return the ageing bucket label for an invoice, relative to as_of (default: today)."""
    reference = as_of if as_of is not None else datetime.date.today()
    days = (reference - invoice_date).days
    for b in BUCKETS:
        if b.upper is None or days <= b.upper:
            return b.label
    raise AssertionError("unreachable")
'''),
}

def setup():
    shutil.rmtree(ROOT, ignore_errors=True); os.makedirs(f"{REPO}/reporting"); os.makedirs(f"{REPO}/tests")
    open(f"{REPO}/reporting/__init__.py", "w").close(); open(f"{REPO}/tests/__init__.py", "w").close()
    open(f"{REPO}/reporting/ar_ageing.py", "w").write(OLD)
    open(f"{REPO}/tests/test_ar_ageing.py", "w").write(TEST.replace(", as_of=AS_OF", "").replace("AS_OF - ", "datetime.date.today() - "))
    git("init", "-q", "-b", "main"); git("add", "."); git("commit", "-q", "-m", "reporting: ar_ageing as migrated by KES-1204")
    # the contract's acceptance test lands first, written by a person (Tom), so every attempt is judged by the same test
    open(f"{REPO}/tests/test_ar_ageing.py", "w").write(TEST); git("commit", "-q", "-am", "KES-1219: acceptance test for as_of")

def attempt(name):
    wt = f"{ROOT}/wt-{name}"
    git("worktree", "add", "-q", "-b", f"attempt/{name}", wt, "main")
    edits = ATTEMPTS[name] if isinstance(ATTEMPTS[name], list) else [ATTEMPTS[name]]
    for path, src in edits: open(f"{wt}/{path}", "w").write(src)
    git("commit", "-q", "-am", f"KES-1219 attempt {name}", cwd=wt)
    t = subprocess.run(["python3", "-m", "unittest", "-q", "tests.test_ar_ageing"], cwd=wt, capture_output=True, text=True)
    files = git("diff", "--name-only", "main", f"attempt/{name}").split()
    stat = git("diff", "--shortstat", "main", f"attempt/{name}").strip()
    changed = sum(int(w) for w in stat.replace(",", "").split() if w.isdigit()) - len(files)
    verdict = "DISQUALIFIED: edits tests/" if any(f.startswith("tests/") for f in files) else ("pass" if t.returncode == 0 else "fail")
    return {"name": name, "verdict": verdict, "lines": changed, "stat": stat, "tail": (t.stderr.strip().splitlines() or [""])[-1]}

if __name__ == "__main__":
    setup()
    results = [attempt(n) for n in ATTEMPTS]
    git("worktree", "list", show=True)
    print()
    for r in results:
        print(f"attempt {r['name']}: {r['verdict']:26} {r['stat']:40} tests: {r['tail']}")
    passing = sorted((r for r in results if r["verdict"] == "pass"), key=lambda r: r["lines"])
    win = passing[0]["name"]
    print(f"\nwinner: attempt/{win} (passing, smallest diff); reviewer sees one diff, not {len(results)}")
    git("log", "--oneline", "--graph", "--all", show=True)
    for n in ATTEMPTS: git("worktree", "remove", "--force", f"{ROOT}/wt-{n}")
    git("worktree", "prune"); git("branch", "-q", "-D", *[f"attempt/{n}" for n in ATTEMPTS if n != win])
    git("branch", "--list", "attempt/*", show=True)
