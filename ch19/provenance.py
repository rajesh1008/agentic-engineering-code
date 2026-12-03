"""Listing 19.4: a frozen provenance record per governed action, appended to a hash-chained JSONL file, queried
afterwards, and checked for tampering. Record fields follow Johnson, Harness Engineering, Ch 58 ("The frozen record");
the hash chain is the 'append_only_hash_chained' line of his Ch 57 readiness policy. Run: python3 provenance.py"""
import hashlib, json, os, shutil
from dataclasses import dataclass, asdict

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work_provenance")
RECIPES = {"rule", "skill", "command", "agent", "transition", "invoke", "approval"}


@dataclass(frozen=True)
class Record:
    seq: int
    recipe: str
    actor: str           # who did it
    owner: str           # who answers for it
    subject: str
    detail: str
    input_digest: str
    output_digest: str
    created_at: str
    prev: str            # hash of the previous line: the chain


def digest(text):
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()[:16]


class Trail:
    def __init__(self, path):
        self.path, self.last, self.n = path, "sha256:genesis", 0

    def append(self, recipe, actor, owner, subject, detail, inp, out, at):
        assert recipe in RECIPES, recipe
        self.n += 1
        r = Record(self.n, recipe, actor, owner, subject, detail, digest(inp), digest(out), at, self.last)
        line = json.dumps(asdict(r), sort_keys=True)
        with open(self.path, "a") as f:
            f.write(line + "\n")
        self.last = digest(line)
        return r


def verify(path):
    prev = "sha256:genesis"
    for i, line in enumerate(open(path), 1):
        rec = json.loads(line)
        if rec["prev"] != prev:
            return f"BROKEN at line {i} (seq {rec['seq']}): prev does not match the hash of line {i - 1}"
        prev = digest(line.rstrip("\n"))
    return f"intact: {i} records, head {prev}"


def query(path, **where):
    for line in open(path):
        rec = json.loads(line)
        if all(rec.get(k) == v for k, v in where.items()):
            yield rec


if __name__ == "__main__":
    shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK)
    p = os.path.join(WORK, "audit.jsonl")
    t = Trail(p)
    diff_1311 = "importers/brackley.py +212 -0 ..."
    t.append("approval", "human:sam", "sam", "contract:KES-1341", "contract signed", "contract v1", "signed", "2028-10-23T17:40:00+01:00")
    t.append("agent", "agent:kflow-build-1:KES-1341", "sam", "work_item:KES-1341", "build session 47 min, GBP 3.10", "contract v1", diff_1311, "2028-10-23T22:47:00+01:00")
    t.append("transition", "kflow", "sam", "work_item:KES-1341", "verify -> merge_new_files (attestations: ci_green, reconciliation 5/0, shared_surface_clear)", diff_1311, "merged 8f2c1a0", "2028-10-23T23:09:00+01:00")
    t.append("transition", "kflow", "sam", "work_item:KES-1342", "verify -> merge_shared REFUSED (shared_surface: importers/base.py)", "diff 1342", "queued for verdict", "2028-10-23T23:14:00+01:00")
    t.append("invoke", "kflow:verify:KES-1344", "sam", "target:statement-archive", "GET /v1/samples timed out at 120 s (attempt 3 of 3) -> dead letter", "req", "timeout", "2028-10-24T00:19:00+01:00")
    t.append("approval", "human:divya", "sam", "work_item:KES-1342", "verdict slot 1 (developer): changes requested, then accepted", "diff 1342 v2", "accept", "2028-10-24T10:05:00+01:00")
    t.append("approval", "human:anjali", "sam", "work_item:KES-1342", "verdict slot 2 (platform): accept", "diff 1342 v2", "accept", "2028-10-24T10:31:00+01:00")
    t.append("transition", "kflow", "sam", "work_item:KES-1342", "merge_shared (chain complete: divya, anjali)", "diff 1342 v2", "merged 41be9d2", "2028-10-24T10:32:00+01:00")
    print(f"wrote {t.n} records to work_provenance/audit.jsonl")
    print("chain check:", verify(p))
    print("\nWho signed the merge of KES-1342, under which rule?")
    for r in query(p, subject="work_item:KES-1342"):
        print(f"  {r['created_at'][11:16]}  {r['recipe']:<10} {r['actor']:<16} owner={r['owner']:<4} {r['detail']}")
    print("\nWhat did the factory do with nobody watching (actor not human)?")
    for r in query(p):
        if not r["actor"].startswith("human:"):
            print(f"  seq {r['seq']}  {r['actor']:<30} {r['detail'][:62]}")
    # someone 'tidies' the trail: changes the refused merge into an allowed one
    lines = open(p).read().splitlines()
    lines[3] = lines[3].replace("merge_shared REFUSED", "merge_shared allowed")
    open(p, "w").write("\n".join(lines) + "\n")
    print("\nafter editing line 4 in place:", verify(p))
    print("payloads stored in the trail: 0 (digests only); bytes on disk:", os.path.getsize(p))
