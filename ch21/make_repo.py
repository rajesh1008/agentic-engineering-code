"""Build the lab repository: a small, fictional slice of Kestrel's payables module, in real git.

    python3 make_repo.py        -> work_payables (branches main, pr-2291, pr-2297)

main     the module as it stood on Friday 11 May 2029 (three outstanding-balance helpers)
pr-2291  the agent's tidy consolidation (KES-1462): one helper instead of three
pr-2297  a feature with extra edits (KES-1470): hold suppliers whose bank details changed
Commit dates are fixed so the hashes are the same on every machine.
"""
import os, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "work_payables")


def env(date):
    return dict(os.environ, GIT_AUTHOR_NAME="kestrel-agent", GIT_AUTHOR_EMAIL="agent@kestrel.example",
                GIT_COMMITTER_NAME="kestrel-agent", GIT_COMMITTER_EMAIL="agent@kestrel.example",
                GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date, GIT_CONFIG_GLOBAL="/dev/null",
                GIT_CONFIG_SYSTEM="/dev/null")


def git(*a, date="2029-05-11T09:00:00+0100"):
    r = subprocess.run(["git", *a], cwd=REPO, env=env(date), capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout


def write(files):
    for path, text in files.items():
        p = os.path.join(REPO, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text.lstrip("\n"))


MODELS = '''
"""Payables records. Amounts are integer pence."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Invoice:
    id: str
    supplier: str
    amount_p: int
    due: str
    approved: bool = True


@dataclass(frozen=True)
class Payment:
    invoice_id: str
    amount_p: int
    status: str  # proposed | exported | cleared | returned
'''

BALANCES = '''
"""Supplier balances shown on the payables screens."""


def outstanding_amount(invoice, payments):
    """Amount still owed on an invoice, in pence."""
    paid = sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status == "cleared")
    return max(invoice.amount_p - paid, 0)


def supplier_balance(supplier, invoices, payments):
    return sum(outstanding_amount(i, payments) for i in invoices if i.supplier == supplier)


def suppliers_owed(invoices, payments):
    owed = {}
    for inv in invoices:
        amt = outstanding_amount(inv, payments)
        if amt:
            owed[inv.supplier] = owed.get(inv.supplier, 0) + amt
    return owed
'''

PROPOSAL = '''
"""The weekly payment proposal: approved supplier invoices with something left to pay.
The customer's finance team reviews the proposal and uploads it to their bank."""

MAX_LINES = 500


def _open_balance(invoice, payments):
    paid = sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status in ("exported", "cleared"))
    return max(invoice.amount_p - paid, 0)


def build_proposal(invoices, payments, held_suppliers=(), limit=MAX_LINES):
    lines = []
    for inv in sorted(invoices, key=lambda i: (i.due, i.id)):
        if not inv.approved or inv.supplier in held_suppliers:
            continue
        amount = _open_balance(inv, payments)
        if amount > 0:
            lines.append((inv.supplier, inv.id, amount))
    return lines[:limit]


def proposal_total(lines):
    return sum(amount for _, _, amount in lines)
'''

AGEING = '''
"""Aged creditors report: what is owed, how late, and what is already with the bank."""
from datetime import date


def remaining(invoice, payments):
    paid = sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status == "cleared")
    return max(invoice.amount_p - paid, 0)


def in_flight(invoice, payments):
    return sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status == "exported")


def ageing_row(invoice, payments, today):
    days = (date.fromisoformat(today) - date.fromisoformat(invoice.due)).days
    return {"invoice": invoice.id, "remaining": remaining(invoice, payments),
            "in_flight": in_flight(invoice, payments), "days_overdue": max(days, 0)}
'''

TESTS = {
    "tests/__init__.py": "",
    "payables/__init__.py": "",
    "tests/test_balances.py": '''
import unittest
from payables.models import Invoice, Payment
from payables.balances import outstanding_amount, supplier_balance


class Balances(unittest.TestCase):
    def test_cleared_payment_reduces_balance(self):
        inv = Invoice("INV-1", "Medway Timber", 10_000, "2029-05-01")
        self.assertEqual(outstanding_amount(inv, [Payment("INV-1", 4_000, "cleared")]), 6_000)

    def test_returned_payment_does_not(self):
        inv = Invoice("INV-1", "Medway Timber", 10_000, "2029-05-01")
        self.assertEqual(outstanding_amount(inv, [Payment("INV-1", 4_000, "returned")]), 10_000)

    def test_supplier_balance(self):
        invs = [Invoice("A", "S1", 500, "2029-05-01"), Invoice("B", "S1", 700, "2029-05-02")]
        self.assertEqual(supplier_balance("S1", invs, [Payment("A", 500, "cleared")]), 700)
''',
    "tests/test_proposal.py": '''
import unittest
from payables.models import Invoice, Payment
from payables.proposal import build_proposal, proposal_total

INVOICES = [Invoice("INV-1", "Medway Timber", 186_400, "2029-05-03"),
            Invoice("INV-2", "Calder Fixings", 12_050, "2029-05-04"),
            Invoice("INV-3", "Calder Fixings", 9_900, "2029-05-07", approved=False),
            Invoice("INV-4", "Brigg Lighting", 44_000, "2029-05-09")]


class Proposal(unittest.TestCase):
    def test_paid_invoices_drop_out(self):
        lines = build_proposal(INVOICES, [Payment("INV-1", 186_400, "cleared")])
        self.assertEqual([l[1] for l in lines], ["INV-2", "INV-4"])

    def test_part_payment_leaves_the_rest(self):
        lines = build_proposal(INVOICES, [Payment("INV-4", 4_000, "cleared")])
        self.assertIn(("Brigg Lighting", "INV-4", 40_000), lines)

    def test_unapproved_and_held_are_skipped(self):
        lines = build_proposal(INVOICES, [], held_suppliers={"Medway Timber"})
        self.assertEqual([l[1] for l in lines], ["INV-2", "INV-4"])

    def test_total(self):
        self.assertEqual(proposal_total(build_proposal(INVOICES, [])), 242_450)
''',
    "tests/test_ageing.py": '''
import unittest
from payables.models import Invoice, Payment
from payables.ageing import ageing_row


class Ageing(unittest.TestCase):
    def test_row_shows_remaining_and_in_flight(self):
        inv = Invoice("INV-9", "Brigg Lighting", 30_000, "2029-04-30")
        row = ageing_row(inv, [Payment("INV-9", 10_000, "cleared"), Payment("INV-9", 5_000, "exported")],
                         "2029-05-11")
        self.assertEqual(row, {"invoice": "INV-9", "remaining": 20_000, "in_flight": 5_000,
                               "days_overdue": 11})
''',
}

# ---- pr-2291: the tidy consolidation -------------------------------------------------------
PROPOSAL_2291 = '''
"""The weekly payment proposal: approved supplier invoices with something left to pay.
The customer's finance team reviews the proposal and uploads it to their bank."""
from .balances import outstanding_amount

MAX_LINES = 500


def build_proposal(invoices, payments, held_suppliers=(), limit=MAX_LINES):
    lines = []
    for inv in sorted(invoices, key=lambda i: (i.due, i.id)):
        if not inv.approved or inv.supplier in held_suppliers:
            continue
        amount = outstanding_amount(inv, payments)
        if amount > 0:
            lines.append((inv.supplier, inv.id, amount))
    return lines[:limit]


def proposal_total(lines):
    return sum(amount for _, _, amount in lines)
'''

AGEING_2291 = '''
"""Aged creditors report: what is owed, how late, and what is already with the bank."""
from datetime import date

from .balances import outstanding_amount


def in_flight(invoice, payments):
    return sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status == "exported")


def ageing_row(invoice, payments, today):
    days = (date.fromisoformat(today) - date.fromisoformat(invoice.due)).days
    return {"invoice": invoice.id, "remaining": outstanding_amount(invoice, payments),
            "in_flight": in_flight(invoice, payments), "days_overdue": max(days, 0)}
'''

BALANCES_2291 = BALANCES.replace(
    '    """Amount still owed on an invoice, in pence."""',
    '    """Amount still owed on an invoice, in pence.\n\n'
    '    The single source of truth for outstanding balances (payables screens, proposal,\n'
    '    ageing). Payments count once they have cleared.\n    """')

# ---- pr-2297: bank-detail change hold, with extra edits ------------------------------------
MODELS_2297 = MODELS + '''

@dataclass(frozen=True)
class BankChange:
    supplier: str
    changed_on: str
'''

PROPOSAL_2297 = '''
"""The weekly payment proposal: approved supplier invoices with something left to pay.
The customer's finance team reviews the proposal and uploads it to their bank."""
from datetime import date

MAX_LINES = 1000


def _open_balance(invoice, payments):
    paid = sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status in ("exported", "cleared"))
    return max(invoice.amount_p - paid, 0)


HOLD_DAYS = 14


def recently_changed(bank_changes, run_date):
    run = date.fromisoformat(run_date)
    return {c.supplier for c in bank_changes
            if 0 <= (run - date.fromisoformat(c.changed_on)).days < HOLD_DAYS}


def build_proposal(invoices, payments, held_suppliers=(), limit=MAX_LINES, bank_changes=(), run_date=None):
    held = set(held_suppliers)
    if run_date:
        held |= recently_changed(bank_changes, run_date)
    lines = []
    for inv in sorted(invoices, key=lambda i: (i.due, i.id)):
        if not inv.approved or inv.supplier in held:
            continue
        amount = _open_balance(inv, payments)
        if amount > 0:
            lines.append((inv.supplier, inv.id, amount))
    return lines[:limit]


def proposal_total(lines):
    return sum(line[2] for line in lines)
'''

AGEING_2297 = AGEING.replace(
    '''def in_flight(invoice, payments):
    return sum(p.amount_p for p in payments
               if p.invoice_id == invoice.id and p.status == "exported")''',
    '''def in_flight(invoice, payments):
    total = 0
    for p in payments:
        if p.invoice_id == invoice.id and p.status == "exported":
            total += p.amount_p
    return total''')

BALANCES_2297 = BALANCES + '''

def format_sort_code(raw):
    digits = "".join(ch for ch in raw if ch.isdigit())
    return "-".join(digits[i:i + 2] for i in range(0, 6, 2))
'''

TEST_HOLD = '''
import unittest
from payables.models import BankChange, Invoice
from payables.proposal import build_proposal


class BankDetailHold(unittest.TestCase):
    def test_supplier_with_new_bank_details_is_held(self):
        invs = [Invoice("INV-7", "Medway Timber", 1_000, "2029-05-20"),
                Invoice("INV-8", "Calder Fixings", 2_000, "2029-05-20")]
        lines = build_proposal(invs, [], bank_changes=[BankChange("Medway Timber", "2029-05-21")],
                               run_date="2029-05-28")
        self.assertEqual([l[1] for l in lines], ["INV-8"])

    def test_old_change_is_not_held(self):
        invs = [Invoice("INV-7", "Medway Timber", 1_000, "2029-05-20")]
        lines = build_proposal(invs, [], bank_changes=[BankChange("Medway Timber", "2029-04-01")],
                               run_date="2029-05-28")
        self.assertEqual(len(lines), 1)
'''


def main():
    if os.path.exists(REPO):
        shutil.rmtree(REPO)
    os.makedirs(REPO)
    git("init", "-q", "-b", "main")
    write({"payables/models.py": MODELS, "payables/balances.py": BALANCES, "payables/proposal.py": PROPOSAL,
           "payables/ageing.py": AGEING, **TESTS})
    git("add", "-A"); git("commit", "-q", "-m", "payables as of 11 May 2029", date="2029-05-10T18:00:00+0100")
    git("checkout", "-q", "-b", "pr-2291")
    write({"payables/proposal.py": PROPOSAL_2291, "payables/ageing.py": AGEING_2291,
           "payables/balances.py": BALANCES_2291})
    git("add", "-A")
    git("commit", "-q", "-m", "KES-1462: consolidate outstanding-balance helpers", date="2029-05-11T10:22:00+0100")
    git("checkout", "-q", "main")
    git("checkout", "-q", "-b", "pr-2297")
    write({"payables/models.py": MODELS_2297, "payables/proposal.py": PROPOSAL_2297,
           "payables/ageing.py": AGEING_2297, "payables/balances.py": BALANCES_2297,
           "tests/test_hold.py": TEST_HOLD})
    git("add", "-A")
    git("commit", "-q", "-m", "KES-1470: hold suppliers whose bank details changed", date="2029-05-28T11:05:00+0100")
    git("checkout", "-q", "main")
    for b in ("main", "pr-2291", "pr-2297"):
        print(f"{b:8} {git('rev-parse', '--short', b).strip()}  {git('log', '-1', '--format=%s', b).strip()}")


if __name__ == "__main__":
    main()
