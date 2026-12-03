"""effects.py - idempotent side effects for agents (Chapter 23, Listing 23.4).

Reserve, call, commit (Koenigstein Ch2 Example 2-8; Kestrel's kbg effects.db from Chapter 17), with two additions an
agent service needs:
  * the KEY comes from business identity chosen by the harness (tenant, unit of work, effect, version), never from
    the model, because a re-run agent writes new text and mints new identifiers for the same intent;
  * the FINGERPRINT covers the decision fields only (customer, invoice, amount, reason), not the prose, so a re-run
    that words the same credit note differently is a duplicate, and one that changes the amount is a conflict.
States: in_flight -> committed | unknown (outcome lost: timeout after dispatch) ; unknown -> committed via read-back.
"""
import hashlib
import json
import sqlite3
import threading
import time


def business_key(tenant, unit, effect, version=1):
    return f"{tenant}:{unit}:{effect}:v{version}"


def fingerprint(payload, fields):
    core = {f: payload[f] for f in fields}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16]


class Conflict(Exception):
    """Same key, different decision (HTTP 422 in the IETF Idempotency-Key draft)."""


class InFlight(Exception):
    """Same key is being executed right now (HTTP 409 in the draft). Do not execute; wait or poll."""


class OutcomeUnknown(Exception):
    """A previous attempt was dispatched and its outcome was lost. Read back before doing anything else."""


class EffectStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.db.execute("""CREATE TABLE IF NOT EXISTS effects (key TEXT PRIMARY KEY, fp TEXT NOT NULL,
            status TEXT NOT NULL, result TEXT, run TEXT, at REAL)""")

    def _row(self, key):
        return self.db.execute("SELECT fp, status, result FROM effects WHERE key=?", (key,)).fetchone()

    def execute(self, key, payload, fields, call, run="", read_back=None):
        """Run call(payload, key) at most once per key. Returns (result, how)."""
        fp = fingerprint(payload, fields)
        with self.lock:
            try:
                self.db.execute("INSERT INTO effects VALUES (?,?,?,?,?,?)", (key, fp, "in_flight", None, run, time.time()))
                mine = True
            except sqlite3.IntegrityError:
                mine = False
                prev_fp, status, result = self._row(key)
        if not mine:
            if prev_fp != fp:
                raise Conflict(f"{key}: decision differs from the recorded one")
            if status == "committed":
                return json.loads(result), "replayed"
            if status == "unknown":
                if read_back is None:
                    raise OutcomeUnknown(key)
                found = read_back(key)
                if found is None:
                    raise OutcomeUnknown(f"{key}: target has no record yet; still in flight or lost")
                self._commit(key, found)
                return found, "recovered by read-back"
            raise InFlight(key)
        try:
            result = call(payload, key)
        except TimeoutError:
            with self.lock:
                self.db.execute("UPDATE effects SET status='unknown' WHERE key=?", (key,))
            raise
        except Exception:
            with self.lock:                      # the call definitely did not happen: release the key
                self.db.execute("DELETE FROM effects WHERE key=?", (key,))
            raise
        self._commit(key, result)
        return result, "executed"

    def _commit(self, key, result):
        with self.lock:
            self.db.execute("UPDATE effects SET status='committed', result=? WHERE key=?", (json.dumps(result), key))
