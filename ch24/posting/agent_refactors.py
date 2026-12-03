"""Three refactors an agent proposed for posting/legacy/post.py in April 2030 (lab versions)."""
import uuid, datetime

def _journal(db, gross, vat, now):
    rows = [("2200 VAT control", vat), ("1200 Bank", gross - vat), ("1100 Debtors", -gross)]
    for account, amount in rows:
        db.execute("INSERT journal (id, account, amount_p, at)", str(uuid.uuid4()), account, amount, now.isoformat())

def tidy(db, notify, decision, now=None):
    """Extracts a journal helper; writes the same rows in a different order inside the transaction."""
    now = now or datetime.datetime.now(); db.begin()
    for inv in decision["invoices"]:
        db.execute("UPDATE invoice SET status='paid' WHERE id=?", inv)
    gross = decision["amount_p"]; _journal(db, gross, gross * 20 // 120, now)
    notify("payment-received", decision["customer"], gross)
    db.execute("INSERT audit (id, line, at)", str(uuid.uuid4()), decision["line"], now.isoformat()); db.commit()

def notify_after_commit(db, notify, decision, now=None):
    """Moves the customer notification after the commit ('so we never email about a payment we failed to post')."""
    now = now or datetime.datetime.now(); db.begin()
    for inv in decision["invoices"]:
        db.execute("UPDATE invoice SET status='paid' WHERE id=?", inv)
    gross = decision["amount_p"]; _journal(db, gross, gross * 20 // 120, now)
    db.execute("INSERT audit (id, line, at)", str(uuid.uuid4()), decision["line"], now.isoformat()); db.commit()
    notify("payment-received", decision["customer"], gross)

def round_half_up(db, notify, decision, now=None):
    """Replaces integer division with Decimal rounding 'to match ADR-0004'."""
    from decimal import Decimal, ROUND_HALF_UP
    now = now or datetime.datetime.now(); db.begin()
    for inv in decision["invoices"]:
        db.execute("UPDATE invoice SET status='paid' WHERE id=?", inv)
    gross = decision["amount_p"]
    vat = int((Decimal(gross) * 20 / 120).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    _journal(db, gross, vat, now)
    notify("payment-received", decision["customer"], gross)
    db.execute("INSERT audit (id, line, at)", str(uuid.uuid4()), decision["line"], now.isoformat()); db.commit()
