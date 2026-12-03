"""A bitemporal fact store: every fact has a valid-time interval and a record-time interval.

valid time   when the fact was true in the world        [valid_from, valid_to)
record time  when the store believed it                 [recorded_at, retracted_at)

Nothing is updated in place. A correction closes the old belief (sets retracted_at) and records new rows,
so the store can answer both "what is true now?" and "what did we believe on 20 January about 15 January?".
Dates are ISO strings (YYYY-MM-DD), which order correctly as text.
"""
import sqlite3

FOREVER = "9999-12-31"


class FactStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, tenant TEXT, subject TEXT, value TEXT,
               valid_from TEXT, valid_to TEXT, recorded_at TEXT, retracted_at TEXT,
               source TEXT, who TEXT, prov TEXT)""")

    def _believed(self, tenant, subject, at=FOREVER):
        return self.db.execute(
            """SELECT id, value, valid_from, valid_to, source, who, prov FROM facts
               WHERE tenant=? AND subject=? AND recorded_at<=? AND (retracted_at IS NULL OR retracted_at>?)
               ORDER BY valid_from""", (tenant, subject, at, at)).fetchall()

    def assert_fact(self, tenant, subject, value, valid_from, recorded_at, source, who, prov, valid_to=FOREVER):
        """Record that `subject` has `value` over [valid_from, valid_to), as believed from `recorded_at`.
        Overlapping current beliefs are retracted and re-recorded with their intervals trimmed."""
        with self.db:
            for fid, v, vf, vt, src, w, pv in self._believed(tenant, subject):
                if vt <= valid_from or vf >= valid_to:
                    continue                                  # no overlap
                self.db.execute("UPDATE facts SET retracted_at=? WHERE id=?", (recorded_at, fid))
                if vf < valid_from:                           # keep the part before the new interval
                    self._insert(tenant, subject, v, vf, valid_from, recorded_at, src, w, pv)
                if vt > valid_to:                             # keep the part after it
                    self._insert(tenant, subject, v, valid_to, vt, recorded_at, src, w, pv)
            return self._insert(tenant, subject, value, valid_from, valid_to, recorded_at, source, who, prov)

    def _insert(self, tenant, subject, value, vf, vt, rec, source, who, prov):
        cur = self.db.execute("INSERT INTO facts(tenant,subject,value,valid_from,valid_to,recorded_at,retracted_at,"
                              "source,who,prov) VALUES (?,?,?,?,?,?,NULL,?,?,?)",
                              (tenant, subject, value, vf, vt, rec, source, who, prov))
        return cur.lastrowid

    def as_of(self, tenant, subject, valid_time, record_time=FOREVER):
        """The value believed at record_time to hold at valid_time, or None."""
        for fid, v, vf, vt, src, w, pv in self._believed(tenant, subject, record_time):
            if vf <= valid_time < vt:
                return {"id": fid, "value": v, "valid_from": vf, "valid_to": vt, "source": src, "who": w, "prov": pv}
        return None

    def subjects(self, tenant):
        return [s for (s,) in self.db.execute("SELECT DISTINCT subject FROM facts WHERE tenant=? ORDER BY subject", (tenant,))]

    def all_versions(self, tenant):
        """Every row ever recorded (the naive 'just embed everything' corpus)."""
        return [dict(zip(("id", "subject", "value", "valid_from", "valid_to", "recorded_at", "retracted_at"), r))
                for r in self.db.execute("""SELECT id, subject, value, valid_from, valid_to, recorded_at, retracted_at
                                            FROM facts WHERE tenant=? ORDER BY id""", (tenant,))]

    def history(self, tenant, subject):
        return self.db.execute("""SELECT value, valid_from, valid_to, recorded_at, retracted_at FROM facts
                                  WHERE tenant=? AND subject=? ORDER BY id""", (tenant, subject)).fetchall()

    def erase_tenant(self, tenant):
        n = self.db.execute("DELETE FROM facts WHERE tenant=?", (tenant,)).rowcount
        self.db.commit()
        return n

    def count(self, tenant=None):
        if tenant is None:
            return self.db.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        return self.db.execute("SELECT COUNT(*) FROM facts WHERE tenant=?", (tenant,)).fetchone()[0]
