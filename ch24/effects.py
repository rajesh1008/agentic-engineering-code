"""Characterising code that writes (Listing 24.9). A recording seam stands in for the database and the notifier,
so each call to the posting path produces an effect log. Scrubbers remove what is meant to vary (generated ids,
clock); the comparison then treats writes inside one transaction as a set and keeps order across commits.
usage: python3 effects.py"""
import re, collections
from posting import legacy_post, agent_refactors

class Recorder:
    """The seam: same methods the posting code calls on the database, plus the notifier, all into one log."""
    def __init__(self):
        self.log, self.txn = [], 0
    def begin(self):
        self.txn += 1; self.log.append(("begin", self.txn))
    def execute(self, sql, *args):
        self.log.append(("sql", self.txn, sql, args))
    def commit(self):
        self.log.append(("commit", self.txn))
    def notify(self, kind, customer, amount):
        self.log.append(("notify", self.txn, kind, customer, amount))

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")

def scrub(entry):
    return tuple("<id>" if isinstance(a, str) and UUID.match(a) else "<now>" if isinstance(a, str) and STAMP.match(a)
                 else scrub(a) if isinstance(a, tuple) else a for a in entry)

def shape(log):
    """Scrubbed effects, grouped into segments separated by commits; order inside a segment ignored."""
    segs, cur = [], collections.Counter()
    for e in map(scrub, log):
        cur[e[:1] + e[2:]] += 1
        if e[0] == "commit":
            segs.append(cur); cur = collections.Counter()
    segs.append(cur)
    return segs

def run(fn, decision):
    r = Recorder(); fn(r, r.notify, decision); return r.log

def compare(name, fn, decisions):
    raw = shaped = 0; notes = collections.Counter()
    for d in decisions:
        old, new = run(legacy_post.post_match, d), run(fn, d)
        raw += old != new
        if shape(old) != shape(new):
            shaped += 1
            o, n = shape(old), shape(new)
            if sum(o, collections.Counter()) == sum(n, collections.Counter()):
                notes["same effects, moved across a commit"] += 1
            else:
                notes["different effects"] += 1
    print(f"  {name:22s} raw log differs {raw:3d}/{len(decisions)}   after scrub+shape {shaped:3d}/{len(decisions)}"
          + "".join(f"   [{k}: {v}]" for k, v in notes.items()))

if __name__ == "__main__":
    decisions = [{"line": f"L{k}", "customer": f"C{k % 7}", "invoices": [f"I{9000 + k}"], "amount_p": 1_000 + 37 * k}
                 for k in range(120)]
    print("legacy against itself (two runs, different ids and clock):")
    compare("legacy_post (rerun)", legacy_post.post_match, decisions)
    print("agent refactors against the legacy effect log:")
    for name in ("tidy", "notify_after_commit", "round_half_up"):
        compare(name, getattr(agent_refactors, name), decisions)
    d = decisions[1]
    print("example, line L1 (gross 1,037p): legacy VAT", d["amount_p"] * 20 // 120, "p; round_half_up VAT",
          [e[3][2] for e in run(agent_refactors.round_half_up, d) if e[0] == "sql" and "VAT" in str(e[3])][0], "p")
