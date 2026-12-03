"""A stand-in for Kestrel's ledger API (sqlite on disk), for the Chapter 18 labs.

Everything that changes the ledger takes an idempotency key: a call repeated with a key the ledger has seen returns
the original result instead of acting twice. Nothing is ever deleted; a statement line is undone by a REVERSAL line
(the ledger is append-only, as real ledgers are). Email is the one effect with no undo at all.
Fault injection for the saga labs: LEDGER_FAULTS="reverse_line:2,disable_feed:refuse" makes the first two
reverse_line calls fail transiently (HTTP 503 stand-in) and every disable_feed call fail permanently."""
import os, sqlite3, json

class Unavailable(Exception): """Transient: try again later."""
class Refused(Exception): """Permanent: the ledger will not do this."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS keys(key TEXT PRIMARY KEY, result TEXT);
CREATE TABLE IF NOT EXISTS feeds(id INTEGER PRIMARY KEY, customer TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS csv(customer TEXT PRIMARY KEY, enabled INTEGER);
CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY, customer TEXT, stmt_id TEXT, amount_p INTEGER,
                                 kind TEXT, reverses INTEGER);
CREATE TABLE IF NOT EXISTS matches(id INTEGER PRIMARY KEY, customer TEXT, invoice TEXT, line_id INTEGER, active INTEGER);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, customer TEXT, template TEXT);
"""

class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None); self.db.executescript(SCHEMA)
        self.db.execute("PRAGMA journal_mode=WAL"); self.db.execute("PRAGMA synchronous=NORMAL")
        self.faults = {}
        for f in filter(None, os.environ.get("LEDGER_FAULTS", "").split(",")):
            name, n = f.split(":"); self.faults[name] = n if n == "refuse" else int(n)
        self.calls = 0

    def close(self): self.db.close()

    def _fault(self, name):
        f = self.faults.get(name)
        if f == "refuse": raise Refused(f"{name}: refused by ledger")
        if isinstance(f, int) and f > 0:
            self.faults[name] = f - 1; raise Unavailable(f"{name}: 503 from ledger")

    def _keyed(self, key, act):
        """Run act() once per key, atomically with recording the key. Without a key, act every time."""
        self.calls += 1
        if key is not None:
            row = self.db.execute("SELECT result FROM keys WHERE key=?", (key,)).fetchone()
            if row: return json.loads(row[0])
        self.db.execute("BEGIN")
        try:
            result = act()
            if key is not None: self.db.execute("INSERT INTO keys VALUES(?,?)", (key, json.dumps(result)))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK"); raise
        return result

    def get_by_key(self, key):
        row = self.db.execute("SELECT result FROM keys WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    # ---- the API the onboarding steps call ----
    def create_feed(self, customer, status, key=None):
        def act():
            return self.db.execute("INSERT INTO feeds(customer,status) VALUES(?,?)", (customer, status)).lastrowid
        return self._keyed(key, act)

    def set_feed(self, feed_id, status, key=None):
        if status == "disabled": self._fault("disable_feed")
        return self._keyed(key, lambda: self.db.execute("UPDATE feeds SET status=? WHERE id=?", (status, feed_id)).rowcount)

    def set_csv(self, customer, enabled, key=None):
        return self._keyed(key, lambda: self.db.execute("INSERT OR REPLACE INTO csv VALUES(?,?)", (customer, int(enabled))).rowcount)

    def post_line(self, customer, stmt_id, amount_p, key=None):
        return self._keyed(key, lambda: self.db.execute(
            "INSERT INTO lines(customer,stmt_id,amount_p,kind) VALUES(?,?,?, 'line')", (customer, stmt_id, amount_p)).lastrowid)

    def reverse_line(self, line_id, key=None):
        self._fault("reverse_line")
        def act():
            c, s, a = self.db.execute("SELECT customer,stmt_id,amount_p FROM lines WHERE id=?", (line_id,)).fetchone()
            return self.db.execute("INSERT INTO lines(customer,stmt_id,amount_p,kind,reverses) VALUES(?,?,?,'reversal',?)",
                                   (c, s, -a, line_id)).lastrowid
        return self._keyed(key, act)

    def match(self, customer, invoice, line_id, key=None):
        self._fault("match")
        def act():
            row = self.db.execute("SELECT id FROM matches WHERE customer=? AND invoice=? AND active=1", (customer, invoice)).fetchone()
            if row: return row[0]                       # the matching engine will not match an invoice twice
            return self.db.execute("INSERT INTO matches(customer,invoice,line_id,active) VALUES(?,?,?,1)",
                                   (customer, invoice, line_id)).lastrowid
        return self._keyed(key, act)

    def unmatch(self, match_id, key=None):
        return self._keyed(key, lambda: self.db.execute("UPDATE matches SET active=0 WHERE id=?", (match_id,)).rowcount)

    def send_email(self, customer, template, key=None):
        """The provider does not de-duplicate; the key here only records what we sent, for reconciliation."""
        self.calls += 1
        mid = self.db.execute("INSERT INTO outbox(customer,template) VALUES(?,?)", (customer, template)).lastrowid
        if key is not None: self.db.execute("INSERT OR IGNORE INTO keys VALUES(?,?)", (key, json.dumps(mid)))
        return mid

    # ---- what Priyanka's reconciliation sees ----
    def report(self, customer):
        q = lambda s, *a: self.db.execute(s, (customer,) + a).fetchone()[0]
        reversed_ids = "SELECT reverses FROM lines WHERE customer=? AND kind='reversal'"
        active = f"FROM lines WHERE customer=? AND kind='line' AND id NOT IN ({reversed_ids})"
        return {
            "feeds_live": q("SELECT COUNT(*) FROM feeds WHERE customer=? AND status='live'"),
            "feeds_shadow": q("SELECT COUNT(*) FROM feeds WHERE customer=? AND status='shadow'"),
            "feeds_disabled": q("SELECT COUNT(*) FROM feeds WHERE customer=? AND status='disabled'"),
            "csv_upload": "off" if self.db.execute("SELECT enabled FROM csv WHERE customer=?", (customer,)).fetchone() in [(0,)] else "on",
            "rows_in_lines_table": q("SELECT COUNT(*) FROM lines WHERE customer=?"),
            "active_lines": self.db.execute(f"SELECT COUNT(*) {active}", (customer, customer)).fetchone()[0],
            "duplicated_stmt_lines": self.db.execute(
                f"SELECT COUNT(*) FROM (SELECT stmt_id {active} GROUP BY stmt_id HAVING COUNT(*)>1)", (customer, customer)).fetchone()[0],
            "balance_p": q("SELECT COALESCE(SUM(amount_p),0) FROM lines WHERE customer=?"),
            "matches_active": q("SELECT COUNT(*) FROM matches WHERE customer=? AND active=1"),
            "matches_on_a_second_copy": q("SELECT COUNT(*) FROM matches m JOIN lines l ON l.id=m.line_id WHERE m.customer=? "
                                          "AND m.active=1 AND l.id > (SELECT MIN(id) FROM lines WHERE stmt_id=l.stmt_id)"),
            "emails_sent": q("SELECT COUNT(*) FROM outbox WHERE customer=?"),
        }
