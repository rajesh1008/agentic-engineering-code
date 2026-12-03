# ledgerd/posting/legacy/post.py -- lab condensation of the 2017 posting path. Writes; does not return decisions.
import uuid, datetime

def post_match(db, notify, decision, now=None):
    now = now or datetime.datetime.now()
    db.begin()
    for inv in decision["invoices"]:
        db.execute("UPDATE invoice SET status='paid' WHERE id=?", inv)
    gross = decision["amount_p"]
    vat = gross * 20 // 120                        # VAT share of a 20% gross amount, rounded down to the penny
    db.execute("INSERT journal (id, account, amount_p, at)", str(uuid.uuid4()), "1100 Debtors", -gross, now.isoformat())
    db.execute("INSERT journal (id, account, amount_p, at)", str(uuid.uuid4()), "1200 Bank", gross - vat, now.isoformat())
    db.execute("INSERT journal (id, account, amount_p, at)", str(uuid.uuid4()), "2200 VAT control", vat, now.isoformat())
    notify("payment-received", decision["customer"], gross)    # sent before commit since 2017
    db.execute("INSERT audit (id, line, at)", str(uuid.uuid4()), decision["line"], now.isoformat())
    db.commit()
