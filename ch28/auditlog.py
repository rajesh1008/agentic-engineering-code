"""Listing 28.3: a hash-chained audit trail for agent-assisted changes, and the evidence pack an outsider reads.

Every event names who acted (a person, or agent:<profile>:<session> acting on behalf of a person), what they did,
to what, under which charter release, and where the evidence lives. Each row carries the hash of the row before it,
so editing any row breaks every hash after it; the head hash is anchored daily somewhere the writers cannot edit.
Synthetic events; Kestrel Ledger is an illustrative case. Standard library only.
"""
import hashlib, json

GENESIS = "0" * 64


def row_hash(row):
    body = {k: v for k, v in row.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Trail:
    def __init__(self):
        self.rows, self.anchors = [], {}

    def append(self, ts, actor, on_behalf_of, action, target, charter, evidence):
        prev = self.rows[-1]["hash"] if self.rows else GENESIS
        row = {"seq": len(self.rows) + 1, "ts": ts, "actor": actor, "on_behalf_of": on_behalf_of, "action": action,
               "target": target, "charter": charter, "evidence": evidence, "prev": prev}
        row["hash"] = row_hash(row)
        self.rows.append(row)
        return row

    def anchor(self, day):
        """Publish the head hash for `day` somewhere the trail's writers cannot edit (Kestrel: a tracking issue)."""
        self.anchors[day] = self.rows[-1]["hash"]

    def verify(self):
        prev = GENESIS
        for r in self.rows:
            if r["prev"] != prev:
                return False, r["seq"], "prev link broken"
            if row_hash(r) != r["hash"]:
                return False, r["seq"], "row edited after it was written"
            prev = r["hash"]
        for day, h in self.anchors.items():
            if h not in {r["hash"] for r in self.rows}:
                return False, None, f"anchored head for {day} no longer in the trail"
        return True, None, "ok"

    def pack(self, target):
        """The evidence pack for one change, in the order an auditor reads it."""
        return [r for r in self.rows if r["target"] == target]


def kes_2741():
    t = Trail()
    s = "agent:importer:7f3a"
    t.append("2031-02-04T09:12", "divya", None, "ticket.accept", "KES-2741", "3.1.0", "contract KES-2741 v2 (Sam signed)")
    t.append("2031-02-04T09:14", s, "divya", "session.start", "KES-2741", "3.1.0", "kgate session 7f3a, model large@2030-04")
    t.append("2031-02-04T09:58", s, "divya", "policy.check", "KES-2741", "3.1.0", "write importers/pennant_camt.py: allow")
    t.append("2031-02-04T10:31", s, "divya", "pr.open", "KES-2741", "3.1.0", "PR #3102, 6 files, evidence template 6/6")
    t.append("2031-02-04T10:44", "ci", None, "gates.pass", "KES-2741", "3.1.0", "CI run 88112: 2,011 tests, importer eval 0.79")
    t.anchor("2031-02-04")
    t.append("2031-02-05T09:20", "tom", None, "review.approve", "KES-2741", "3.1.0", "explain-back recorded, 14 min")
    t.append("2031-02-05T10:02", "anjali", None, "review.approve", "KES-2741", "3.1.0", "path-owner approval, replay diff clean")
    t.append("2031-02-05T10:05", "tom", None, "pr.merge", "KES-2741", "3.1.0", "merge commit 9c41e2d")
    t.append("2031-02-05T10:40", "deploy", None, "deploy.prod", "KES-2741", "3.1.0", "release 2031.02.05-2")
    t.anchor("2031-02-05")
    return t


def main():
    t = kes_2741()
    ok, seq, why = t.verify()
    print(f"Trail for KES-2741: {len(t.rows)} rows, anchors on {sorted(t.anchors)}; verify: {why}")
    print()
    print("Evidence pack (what the auditor reads)")
    for r in t.pack("KES-2741"):
        who = r["actor"] + (f" for {r['on_behalf_of']}" if r["on_behalf_of"] else "")
        print(f"  {r['seq']:>2} {r['ts']}  {who:<28} {r['action']:<15} charter {r['charter']}  {r['evidence']}")
    print(f"  head {t.rows[-1]['hash'][:16]}...")
    print()
    print("Someone edits row 6 to make Anjali the first approver")
    t.rows[5]["actor"] = "anjali"
    print("  verify:", t.verify())
    print("Someone also recomputes every hash from row 6 onwards")
    for i in range(5, len(t.rows)):
        t.rows[i]["prev"] = t.rows[i - 1]["hash"]
        t.rows[i]["hash"] = row_hash(t.rows[i])
    print("  verify:", t.verify())


if __name__ == "__main__":
    main()
