"""Shared helpers for the Chapter 21 labs: git worktrees, running the suite, and probing functions
at a given commit in a subprocess (so two versions of the same module never share an interpreter)."""
import json, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "work_payables")
TREES = os.path.join(HERE, "work_trees")
ENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null", PYTHONDONTWRITEBYTECODE="1")


def ensure_repo():
    if not os.path.exists(os.path.join(REPO, ".git")):
        subprocess.run([sys.executable, os.path.join(HERE, "make_repo.py")], check=True, capture_output=True)


def git(*a, cwd=REPO, check=True):
    r = subprocess.run(["git", *a], cwd=cwd, env=ENV, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(a)}: {r.stderr}")
    return r.stdout


def tree(ref):
    """A clean checkout of ref in its own directory (git worktree), recreated each run."""
    ensure_repo()
    path = os.path.join(TREES, ref)
    if os.path.exists(path):
        git("worktree", "remove", "--force", path, check=False)
        subprocess.run(["rm", "-rf", path])
    git("worktree", "prune")
    os.makedirs(TREES, exist_ok=True)
    git("worktree", "add", "-q", "--detach", path, ref)
    return path


def run_suite(path):
    r = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=path, env=ENV, capture_output=True, text=True)
    lines = [l for l in r.stderr.strip().splitlines() if l.startswith("Ran ") or l in ("OK",) or l.startswith("FAILED")]
    return r.returncode == 0, " ".join(lines)


PROBE = r'''
import json, sys, importlib
from payables.models import Invoice, Payment
req = json.load(sys.stdin)
mod, name = req["func"].split(":")
fn = getattr(importlib.import_module(mod), name)
out = []
for c in req["cases"]:
    inv = Invoice(*c["invoice"])
    pays = [Payment(*p) for p in c["payments"]]
    out.append(fn(inv, pays))
print(json.dumps(out))
'''

CALLER = r'''
import json, sys
from payables.models import Invoice, Payment
from payables.proposal import build_proposal
from payables.ageing import ageing_row
req = json.load(sys.stdin)
out = {}
for cust, world in req.items():
    invs = [Invoice(*i) for i in world["invoices"]]
    pays = [Payment(*p) for p in world["payments"]]
    out[cust] = {"proposal": build_proposal(invs, pays),
                 "ageing": [ageing_row(i, pays, "2029-05-14") for i in invs]}
print(json.dumps(out))
'''


def probe(path, func, cases):
    r = subprocess.run([sys.executable, "-c", PROBE], cwd=path, env=ENV, input=json.dumps({"func": func, "cases": cases}),
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return json.loads(r.stdout)


def callers(path, worlds):
    r = subprocess.run([sys.executable, "-c", CALLER], cwd=path, env=ENV, input=json.dumps(worlds),
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return json.loads(r.stdout)


STATUSES = ("proposed", "exported", "cleared", "returned")


def balance_cases():
    """Every combination of up to two payments, four statuses, part and full amounts, on one invoice."""
    cases = [{"invoice": ["INV-1", "S1", 10_000, "2029-05-01"], "payments": []}]
    amounts = (4_000, 10_000)
    for s1 in STATUSES:
        for a1 in amounts:
            cases.append({"invoice": ["INV-1", "S1", 10_000, "2029-05-01"], "payments": [["INV-1", a1, s1]]})
            for s2 in STATUSES:
                for a2 in amounts:
                    cases.append({"invoice": ["INV-1", "S1", 10_000, "2029-05-01"],
                                  "payments": [["INV-1", a1, s1], ["INV-1", a2, s2]]})
    return cases


SUPPLIERS = ["Medway Timber", "Calder Fixings", "Brigg Lighting", "Tarn Valley Glass", "Hesketh Plumbing", "Orme Fabrics",
             "Kinder Office Supply", "Wharfe Electrical", "Alder & Sons", "Pendle Print", "Saltaire Tiles", "Ribble Haulage"]


def monday_world(seed=2291, customers=38):
    """A synthetic Monday 14 May 2029, 06:00: each payables customer's approved invoices and payments.
    Customers whose last payment run was exported on Friday 11 May still have those payments 'exported'
    (the bank lines arrive on Tuesday); everyone else's earlier runs have cleared."""
    rng = random.Random(seed)
    worlds = {}
    for n in range(customers):
        cust = f"C{1080 + n}"
        invoices, payments = [], []
        friday_run = rng.random() < 0.15
        for k in range(rng.randint(25, 140)):
            inv_id = f"{cust}-INV-{k + 1:04d}"
            amount = rng.choice([rng.randint(8_000, 90_000), rng.randint(90_000, 900_000)])
            day = rng.randint(1, 31)
            due = f"2029-{4 if day > 14 else 5:02d}-{day if day <= 28 else 28:02d}"
            invoices.append([inv_id, rng.choice(SUPPLIERS), amount, due, True])
            r = rng.random()
            if r < 0.55:
                payments.append([inv_id, amount, "cleared"])
            elif r < 0.63:
                payments.append([inv_id, amount, "exported" if friday_run else "cleared"])
            elif r < 0.68:
                part = amount // 2
                payments.append([inv_id, part, "cleared"])
        worlds[cust] = {"invoices": invoices, "payments": payments}
    return worlds
