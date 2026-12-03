"""An append-only, hash-chained event log with snapshots and effect records, on SQLite.

Three persistence semantics, three tables (Chapter 7, "Three persistence semantics"):
  events     append-only history; each row carries the SHA-256 of (previous hash, canonical event)
  snapshots  folded state at a sequence number; any snapshot can be thrown away and rebuilt
  effects    one row per idempotency key; reserved before the external call, committed after
plus a `pii` side table so personal data can be erased without breaking the chain.
"""
import hashlib
import json
import sqlite3

GENESIS = "0" * 64


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def link(prev_hash, run_id, seq, kind, payload):
    body = canonical({"run": run_id, "seq": seq, "kind": kind, "payload": payload})
    return hashlib.sha256((prev_hash + body).encode("utf-8")).hexdigest()


class EventLog:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS events(run TEXT, seq INTEGER, kind TEXT, payload TEXT,
                prev TEXT, hash TEXT, PRIMARY KEY(run, seq));
            CREATE TABLE IF NOT EXISTS snapshots(run TEXT, seq INTEGER, state TEXT, PRIMARY KEY(run, seq));
            CREATE TABLE IF NOT EXISTS effects(key TEXT PRIMARY KEY, run TEXT, status TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS pii(ref TEXT PRIMARY KEY, tenant TEXT, value TEXT);
            """
        )

    # -- history ---------------------------------------------------------------------------------
    def head(self, run):
        row = self.db.execute("SELECT seq, hash FROM events WHERE run=? ORDER BY seq DESC LIMIT 1", (run,)).fetchone()
        return row if row else (0, GENESIS)

    def append(self, run, kind, payload):
        seq, prev = self.head(run)
        seq += 1
        h = link(prev, run, seq, kind, payload)
        self.db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", (run, seq, kind, canonical(payload), prev, h))
        self.db.commit()
        return seq

    def events(self, run, after=0):
        cur = self.db.execute("SELECT seq, kind, payload FROM events WHERE run=? AND seq>? ORDER BY seq", (run, after))
        return [(s, k, json.loads(p)) for s, k, p in cur]

    def verify(self, run):
        """Return None if the chain is intact, else the first sequence number whose hash does not match."""
        prev = GENESIS
        for seq, kind, payload, p, h in self.db.execute(
                "SELECT seq, kind, payload, prev, hash FROM events WHERE run=? ORDER BY seq", (run,)):
            if p != prev or link(prev, run, seq, kind, json.loads(payload)) != h:
                return seq
            prev = h
        return None

    # -- snapshots -------------------------------------------------------------------------------
    def snapshot(self, run, seq, state):
        self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)", (run, seq, canonical(state)))
        self.db.commit()

    def latest_snapshot(self, run):
        row = self.db.execute("SELECT seq, state FROM snapshots WHERE run=? ORDER BY seq DESC LIMIT 1", (run,)).fetchone()
        return (row[0], json.loads(row[1])) if row else (0, None)

    def replay(self, run, reducer, init, use_snapshot=True):
        """Fold events into state. Returns (state, events_replayed)."""
        seq, state = self.latest_snapshot(run) if use_snapshot else (0, None)
        if state is None:
            seq, state = 0, init()
        tail = self.events(run, after=seq)
        for s, kind, payload in tail:
            state = reducer(state, kind, payload)
        return state, len(tail)

    # -- effects ---------------------------------------------------------------------------------
    def reserve(self, key, run):
        """Claim an idempotency key before calling the outside world. False if it was already claimed."""
        try:
            self.db.execute("INSERT INTO effects VALUES (?,?,?,?)", (key, run, "reserved", None))
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def commit_effect(self, key, result, run, event_payload):
        """Record the result and the event in one transaction."""
        with self.db:
            self.db.execute("UPDATE effects SET status='committed', result=? WHERE key=?", (canonical(result), key))
            seq, prev = self.head(run)
            h = link(prev, run, seq + 1, "effect", event_payload)
            self.db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)",
                            (run, seq + 1, "effect", canonical(event_payload), prev, h))

    def effect_status(self, key):
        row = self.db.execute("SELECT status, result FROM effects WHERE key=?", (key,)).fetchone()
        return (row[0], json.loads(row[1]) if row[1] else None) if row else (None, None)

    def in_flight(self, run):
        return [k for (k,) in self.db.execute("SELECT key FROM effects WHERE run=? AND status='reserved' ORDER BY key", (run,))]

    # -- personal data -----------------------------------------------------------------------------
    def put_pii(self, ref, tenant, value):
        self.db.execute("INSERT OR REPLACE INTO pii VALUES (?,?,?)", (ref, tenant, value))
        self.db.commit()
        return ref

    def get_pii(self, ref):
        row = self.db.execute("SELECT value FROM pii WHERE ref=?", (ref,)).fetchone()
        return row[0] if row else None

    def erase_tenant_pii(self, tenant):
        n = self.db.execute("DELETE FROM pii WHERE tenant=?", (tenant,)).rowcount
        self.db.commit()
        return n


# ---- the task reducer used by the lab -------------------------------------------------------------
def task_init():
    return {"features": {}, "decisions": {}, "session": 0, "branch": None, "commits": {}, "notes": [],
            "next": None, "verify": None, "unsure": []}


def task_reducer(state, kind, p):
    s = json.loads(json.dumps(state))  # pure: never mutate the input
    if kind == "session_start":
        s["session"] = p["session"]
        s["branch"] = p.get("branch", s["branch"])
    elif kind == "feature_started":
        s["features"][p["id"]] = {"title": p["title"], "status": "in_progress"}
    elif kind == "feature_verified":
        f = s["features"].setdefault(p["id"], {"title": p.get("title", p["id"])})
        f["status"] = "passing"
        s["commits"][p["id"]] = p["commit"]
    elif kind == "feature_abandoned":
        s["features"][p["id"]]["status"] = "not_started"
    elif kind == "decision":
        s["decisions"][p["id"]] = {k: p[k] for k in ("subject", "value", "who", "when")}
    elif kind == "next":
        s["next"] = p["text"]
    elif kind == "verify":
        s["verify"] = p["cmd"]
    elif kind == "unsure":
        s["unsure"].append(p["text"])
    elif kind == "note":
        s["notes"].append(p["text"])
    elif kind == "effect":
        s.setdefault("effects", 0)
        s["effects"] += 1
    return s
