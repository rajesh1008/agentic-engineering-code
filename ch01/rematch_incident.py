"""Reproduce Kestrel's January 2026 month-end incident in miniature, then the fix.

Tom's vibe-coded "bulk re-match" admin action posted one adjustment per re-matched payment. It ran as a background
job with automatic retry. The first attempt timed out after posting 212 adjustments; the retry started from the top.
Run:  python3 rematch_incident.py
"""
import sqlite3, hashlib

N_PAYMENTS, TIMEOUT_AFTER = 1840, 212

class Timeout(Exception):
    pass

def setup():
    db = sqlite3.connect(":memory:")
    db.execute("create table adjustment(id integer primary key, payment_id int, pence int, idem text)")
    return db

def vibe_rematch(db, payments, fail_after=None):
    """As generated: loop and insert. No key, no check, commit per row."""
    for n, (pid, pence) in enumerate(payments):
        if fail_after is not None and n == fail_after:
            raise Timeout()
        db.execute("insert into adjustment(payment_id, pence) values (?,?)", (pid, pence))
        db.commit()

def steered_rematch(db, payments, fail_after=None):
    """After review: idempotency key per posting, enforced by a unique index; retries become no-ops."""
    db.execute("create unique index if not exists adj_idem on adjustment(idem)")
    for n, (pid, pence) in enumerate(payments):
        if fail_after is not None and n == fail_after:
            raise Timeout()
        key = hashlib.sha256(f"rematch|2026-01|{pid}|{pence}".encode()).hexdigest()
        db.execute("insert or ignore into adjustment(payment_id, pence, idem) values (?,?,?)", (pid, pence, key))
        db.commit()

def run_with_retry(fn, db, payments):
    try:
        fn(db, payments, fail_after=TIMEOUT_AFTER)
    except Timeout:
        print(f"  attempt 1 timed out after {TIMEOUT_AFTER} postings; job queue retries")
        fn(db, payments)

def report(db, label):
    total, = db.execute("select count(*) from adjustment").fetchone()
    dupes, = db.execute("select count(*) from (select payment_id from adjustment group by payment_id having count(*)>1)").fetchone()
    pence, = db.execute("select coalesce(sum(pence),0) from adjustment").fetchone()
    print(f"  {label}: {total} adjustments for {N_PAYMENTS} payments, {dupes} payments double-posted, total £{pence/100:,.2f}")

payments = [(10_000 + i, 1_000 + (i * 37) % 9_000) for i in range(N_PAYMENTS)]
expected = sum(p for _, p in payments)
print(f"expected total £{expected/100:,.2f}")
print("vibe-coded version")
db = setup(); run_with_retry(vibe_rematch, db, payments); report(db, "result")
print("steered version (idempotency key + unique index)")
db = setup(); run_with_retry(steered_rematch, db, payments); report(db, "result")
