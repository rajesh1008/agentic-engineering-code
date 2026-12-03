"""Listing 7.3: three persistence semantics (checkpoint, event history, effect records) and a crash at the worst moment.

A run posts 212 rematch adjustments to the ledger. The process dies after the ledger has accepted adjustment 97 but
before the harness has recorded anything about it. Four harness designs resume the run; we count what the ledger
ends up holding. stdlib sqlite3 only; the 'ledger' database stands in for the external system.
"""
import json, sqlite3

N, CRASH_AFTER_EFFECT = 212, 97
ITEMS = [{"line": 88000 + i, "pence": (i * 37) % 900 + 100} for i in range(1, N + 1)]

class Crash(Exception): pass

def fresh():
    led = sqlite3.connect(":memory:")
    led.execute("create table postings(n integer, key text, pence integer)")
    led.execute("create unique index k on postings(key) where key is not null")
    h = sqlite3.connect(":memory:")
    h.executescript("""create table checkpoint(run text primary key, next_item integer, status text);
                       create table events(seq integer primary key, run text, kind text, body text);
                       create table effects(key text primary key, run text, item integer, status text, result text);
                       create table snapshots(run text, upto_seq integer, state text);""")
    h.execute("insert into checkpoint values('run-4471', 1, 'running')"); h.commit()
    return led, h

def ledger_post(led, n, item, key=None):
    """The external system. With a key it is idempotent: a repeated key returns the first result."""
    if key:
        row = led.execute("select rowid from postings where key=?", (key,)).fetchone()
        if row: return {"posting": row[0], "replayed": True}
    cur = led.execute("insert into postings values(?,?,?)", (n, key, item["pence"])); led.commit()
    return {"posting": cur.lastrowid, "replayed": False}

def run(design, led, h, crash=True, every=1):
    start = h.execute("select next_item from checkpoint").fetchone()[0]
    for n in range(start, N + 1):
        item, key = ITEMS[n - 1], f"run-4471:adj:{ITEMS[n - 1]['line']}"
        if design.startswith("effects"):
            prior = h.execute("select status, result from effects where key=?", (key,)).fetchone()
            if prior and prior[0] == "committed":
                continue                                            # already happened: reuse, do not repeat
            if prior and design == "effects-nokey":                 # in flight, and the ledger cannot dedupe:
                h.execute("update effects set status='held' where key=?", (key,)); h.commit()
                continue                                            # a person checks the ledger before any retry
            if not prior:
                h.execute("insert into effects values(?,?,?,'in_flight',null)", (key, "run-4471", n)); h.commit()
            res = ledger_post(led, n, item, None if design == "effects-nokey" else key)
        else:
            res = ledger_post(led, n, item)
        if crash and n == CRASH_AFTER_EFFECT:
            raise Crash(f"process killed after ledger accepted item {n}")
        with h:                                                     # one transaction: event + effect + checkpoint
            h.execute("insert into events(run, kind, body) values('run-4471','posted',?)",
                      (json.dumps({"n": n, "posting": res["posting"]}),))
            if design.startswith("effects"):
                h.execute("update effects set status='committed', result=? where key=?", (json.dumps(res), key))
            if n % every == 0 or n == N:
                h.execute("update checkpoint set next_item=?", (n + 1,))
            if design == "effects+snapshot" and n % 50 == 0:
                seq = h.execute("select max(seq) from events").fetchone()[0]
                h.execute("insert into snapshots values('run-4471', ?, ?)", (seq, json.dumps({"posted": n})))

def resume_cost(h):
    """Events the harness must fold to rebuild workflow state: all of them, or only those after the last snapshot."""
    total = h.execute("select count(*) from events").fetchone()[0]
    snap = h.execute("select max(upto_seq) from snapshots").fetchone()[0]
    return total, total - (snap or 0)

designs = [("checkpoint every 25 items", "checkpoint", 25), ("checkpoint every item", "checkpoint", 1),
           ("effect records, ledger has no keys", "effects-nokey", 1),
           ("effect records + idempotency key", "effects", 1), ("effects + snapshot every 50", "effects+snapshot", 1)]
print(f"{'design':<36}{'postings':>9}{'dupes':>6}{'held':>6}{'events folded to rebuild':>26}")
for label, design, every in designs:
    led, h = fresh()
    try:
        run(design, led, h, crash=True, every=every)
    except Crash as e:
        crash_msg = str(e)
    run(design, led, h, crash=False, every=every)                   # a new process resumes from the checkpoint
    posted = led.execute("select count(*) from postings").fetchone()[0]
    dup = posted - led.execute("select count(distinct n) from postings").fetchone()[0]
    total, folded = resume_cost(h)
    held = h.execute("select count(*) from effects where status='held'").fetchone()[0]
    print(f"{label:<36}{posted:>9}{dup:>6}{held:>6}{folded:>15} of {total}")
print(f"\ncrash injected: {crash_msg}")
led, h = fresh()
try: run("effects", led, h)
except Crash: pass
print("effect row left behind:", h.execute("select key, item, status from effects where status!='committed'").fetchall())
