"""Listing 23.5: the dual-write problem at Kestrel's A2A edge, and the transactional outbox that removes it.
An `open_dispute` request must (a) insert the dispute row and (b) publish `dispute.opened` so the desk picks it up.
Three designs over the same 2,000 requests, with the process killed at a random point in 3% of them:
  write-then-publish  : commit the row, then publish (crash between = a dispute nobody is working on)
  publish-then-write  : publish, then commit (crash between = the desk works a dispute that does not exist)
  outbox + inbox      : row and outbox message in ONE transaction; a relay publishes and marks sent (at least once);
                        the consumer records message ids in an inbox table and skips repeats (effectively once)."""
import random
import sqlite3

N, P_CRASH = 2000, 0.03


class Crash(Exception):
    pass


def db():
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE disputes (id TEXT PRIMARY KEY);
        CREATE TABLE outbox (msg TEXT PRIMARY KEY, dispute TEXT, sent INTEGER DEFAULT 0);
        CREATE TABLE inbox (msg TEXT PRIMARY KEY);
        CREATE TABLE worked (dispute TEXT);""")
    return c


def run(design, seed=23):
    rng, c, queue = random.Random(seed), db(), []
    skipped = [0]
    outbox = design.startswith("outbox")
    crash_at = lambda point: rng.random() < P_CRASH / 2 and point

    def consume():
        while queue:
            msg, d = queue.pop(0)
            if design == "outbox + inbox":
                try:
                    with c:
                        c.execute("INSERT INTO inbox VALUES (?)", (msg,))
                        c.execute("INSERT INTO worked VALUES (?)", (d,))
                except sqlite3.IntegrityError:
                    skipped[0] += 1
                    continue                       # already processed: skip the repeat
            else:
                c.execute("INSERT INTO worked VALUES (?)", (d,))

    def relay():
        for msg, d in c.execute("SELECT msg, dispute FROM outbox WHERE sent=0 ORDER BY rowid").fetchall():
            queue.append((msg, d))
            if crash_at("relay"):
                continue                           # published, crashed before marking sent: redelivered next pass
            with c:
                c.execute("UPDATE outbox SET sent=1 WHERE msg=?", (msg,))

    for i in range(N):
        d = f"D-{7000 + i}"
        try:
            if design == "write-then-publish":
                with c:
                    c.execute("INSERT INTO disputes VALUES (?)", (d,))
                if crash_at("between"):
                    raise Crash
                queue.append((f"m{i}", d))
            elif design == "publish-then-write":
                queue.append((f"m{i}", d))
                if crash_at("between"):
                    raise Crash
                with c:
                    c.execute("INSERT INTO disputes VALUES (?)", (d,))
            elif outbox:
                with c:
                    c.execute("INSERT INTO disputes VALUES (?)", (d,))
                    c.execute("INSERT INTO outbox (msg, dispute) VALUES (?, ?)", (f"m{i}", d))
                relay()
        except Crash:
            pass
        consume()
    if outbox:
        relay(); relay(); consume()                # restart: relay drains anything unsent
    rows = {r[0] for r in c.execute("SELECT id FROM disputes")}
    worked = [r[0] for r in c.execute("SELECT dispute FROM worked")]
    ws = set(worked)
    return len(rows), len(rows - ws), len(ws - rows), len(worked) - len(ws), skipped[0]


if __name__ == "__main__":
    print(f"{N} open_dispute requests; process killed at a random point in ~{P_CRASH:.0%} of them (seed 23)")
    print(f"{'design':<21}{'disputes':>9}{'never worked':>14}{'ghost work':>12}{'worked twice':>14}{'repeats skipped':>17}")
    for d in ("write-then-publish", "publish-then-write", "outbox, no inbox", "outbox + inbox"):
        rows, orphan, ghost, twice, skip = run(d)
        print(f"{d:<21}{rows:>9}{orphan:>14}{ghost:>12}{twice:>14}{skip:>17}")
