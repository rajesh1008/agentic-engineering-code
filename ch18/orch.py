"""Listings 18.2-18.4 and 18.6: a small durable orchestrator, standard library only.

The workflow is DATA: nodes and guarded edges. The engine is plain code: no model decides what runs next.
  check(wf)   is the workflow a reducible graph? (dominators; back edges must close on a header with a bound
              and an exit hatch; with back edges removed the rest must be a DAG)
  Run         walks the graph with three kinds of durable state in one sqlite file (after Koenigstein, Ch 2):
              checkpoint (where to continue), events (what happened), effects (reserved before a call,
              committed after it; a reserved-but-uncommitted effect is reconciled with the system, never re-fired blind)
  saga        each node that changes the world names its compensation; on failure BEFORE the pivot the engine runs
              compensations in reverse; AFTER the pivot it only moves forward (retry, then park for a person);
              a compensation that cannot complete leaves the run 'stuck' and raises a dead letter (Garcia-Molina 1987)
  interrupt   a step may raise Interrupt(...): the run persists, exits with status 'waiting', and resumes after
              resolve() records a person's answer. No process is held open while it waits."""
import json, os, signal, sqlite3

class Interrupt(Exception):
    def __init__(self, question, options, recommendation, cost_of_wrong_guess, resume_state):
        super().__init__(question)
        self.record = dict(question=question, options=options, recommendation=recommendation,
                           cost_of_wrong_guess=cost_of_wrong_guess, resume_state=resume_state)
class StepFailed(Exception): """Permanent failure of a forward step."""
class Killed(BaseException): """In-process stand-in for SIGKILL (scorecard.py): nothing after it runs."""
KILL = None   # (node, n): raise Killed after the nth call of that node returns, before it is recorded
from ledger import Unavailable, Refused

# ---------------------------------------------------------------- the reducibility check
def dominators(wf):
    nodes = list(wf["nodes"]); preds = {n: [a for a, b, _ in wf["edges"] if b == n] for n in nodes}
    dom = {n: set(nodes) for n in nodes}; dom[wf["start"]] = {wf["start"]}
    changed = True
    while changed:
        changed = False
        for n in nodes:
            if n == wf["start"]: continue
            ps = [dom[p] for p in preds[n]]
            new = {n} | (set.intersection(*ps) if ps else set())
            if new != dom[n]: dom[n], changed = new, True
    return dom

def sccs(nodes, edges):
    """Strongly connected components with more than one node (Tarjan), i.e. the cycles left after back edges go."""
    idx, low, stack, on, out, n = {}, {}, [], set(), [], [0]
    def visit(v):
        idx[v] = low[v] = n[0]; n[0] += 1; stack.append(v); on.add(v)
        for a, b in edges:
            if a != v: continue
            if b not in idx: visit(b); low[v] = min(low[v], low[b])
            elif b in on: low[v] = min(low[v], idx[b])
        if low[v] == idx[v]:
            comp = set()
            while True:
                w = stack.pop(); on.discard(w); comp.add(w)
                if w == v: break
            if len(comp) > 1: out.append(comp)
    for v in nodes:
        if v not in idx: visit(v)
    return out

def check(wf):
    dom = dominators(wf); problems = []
    back = [(a, b) for a, b, _ in wf["edges"] if b in dom[a]]           # edge into a node that dominates its source
    forward = [(a, b) for a, b, _ in wf["edges"] if (a, b) not in back]
    indeg = {n: 0 for n in wf["nodes"]}
    for a, b in forward: indeg[b] += 1
    ready = [n for n in wf["nodes"] if indeg[n] == 0]; seen = 0
    while ready:
        n = ready.pop(); seen += 1
        for a, b in forward:
            if a == n:
                indeg[b] -= 1
                if indeg[b] == 0: ready.append(b)
    if seen < len(wf["nodes"]):
        for cyc in sccs(wf["nodes"], forward):
            entries = sorted({b for a, b in forward if b in cyc and a not in cyc})
            problems.append(f"IRREDUCIBLE: cycle {sorted(cyc)} is entered at {entries}; no single header dominates it")
    for a, h in back:
        loop = wf["nodes"][h].get("loop")
        if not loop or "bound" not in loop: problems.append(f"back edge {a}->{h}: header {h} has no bound")
        elif not any(x == h or x == a for x, y, g in wf["edges"] if y == loop.get("exit")):
            problems.append(f"back edge {a}->{h}: no exit hatch edge to {loop.get('exit')}")
    return back, problems

# ---------------------------------------------------------------- the durable run
SCHEMA = """CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, type TEXT, node TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS effects(key TEXT PRIMARY KEY, node TEXT, status TEXT, result TEXT);"""

class Run:
    def __init__(self, path, wf, steps, comps):
        self.db = sqlite3.connect(path, isolation_level=None); self.db.executescript(SCHEMA)
        self.wf, self.steps, self.comps = wf, steps, comps
        self.stats = dict(called=0, skipped=0, reconciled=0)

    # three kinds of state
    def get(self, k, default=None):
        row = self.db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return json.loads(row[0]) if row else default
    def put(self, k, v): self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v)))
    def event(self, type_, node, **data):
        self.db.execute("INSERT INTO events(type,node,data) VALUES(?,?,?)", (type_, node, json.dumps(data)))

    def effect(self, node, key, call, lookup):
        """Reserve the key, make the call, commit. On resume: skip committed; reconcile reserved via lookup(key)."""
        row = self.db.execute("SELECT status,result FROM effects WHERE key=?", (key,)).fetchone()
        if row and row[0] == "committed":
            self.stats["skipped"] += 1; return json.loads(row[1])
        if row and row[0] == "reserved":
            found = lookup(key)
            if found is not None:
                self.db.execute("UPDATE effects SET status='committed', result=? WHERE key=?", (json.dumps(found), key))
                self.event("reconciled", node, key=key); self.stats["reconciled"] += 1; return found
        else:
            self.db.execute("INSERT INTO effects VALUES(?,?,'reserved',NULL)", (key, node))
        result = call(); self.stats["called"] += 1
        if KILL and KILL[0] == node and self.db.execute("SELECT COUNT(*) FROM effects WHERE node=?", (node,)).fetchone()[0] == KILL[1]:
            raise Killed()
        crash = os.environ.get("CRASH_AT", "")            # node:n -> SIGKILL after the nth call of that node returns
        if crash and crash.split(":")[0] == node:
            n = self.db.execute("SELECT COUNT(*) FROM effects WHERE node=?", (node,)).fetchone()[0]
            if n == int(crash.split(":")[1]): os.kill(os.getpid(), signal.SIGKILL)
        self.db.execute("BEGIN")
        self.db.execute("UPDATE effects SET status='committed', result=? WHERE key=?", (json.dumps(result), key))
        self.event("effect", node, key=key)
        self.db.execute("COMMIT")
        return result

    def next_node(self, node, out):
        loopcount = self.get("loops", {})
        for a, b, guard in self.wf["edges"]:
            if a != node: continue
            if guard is None: return b
            ok = out.get("passed", False)
            if guard == "passed" and ok: return b
            if guard == "retry" and not ok:
                bound = self.wf["nodes"][b]["loop"]["bound"]
                if loopcount.get(b, 1) < bound:
                    loopcount[b] = loopcount.get(b, 1) + 1; self.put("loops", loopcount)
                    self.event("back_edge", node, to=b, attempt=loopcount[b]); return b
            if guard == "exhausted" and not ok: return b
        raise RuntimeError(f"no edge out of {node}")

    def run(self, ctx):
        status = self.get("status", "running")
        if status in ("done", "compensated", "stuck", "parked"): return status
        node = self.get("checkpoint", self.wf["start"])
        self.event("resume" if self.get("started") else "start", node); self.put("started", True)
        while node != self.wf["end"]:
            spec = self.wf["nodes"][node]; tries = 0
            while True:
                try:
                    out = self.steps[node](self, ctx) or {}; break
                except Interrupt as i:
                    self.put("interrupt", i.record); self.put("status", "waiting"); self.put("checkpoint", node)
                    self.event("interrupt", node, question=i.record["question"]); return "waiting"
                except Unavailable as e:
                    tries += 1; self.event("transient", node, error=str(e), attempt=tries)
                    if tries <= spec.get("retry", 2): continue
                    return self.fail(node, f"{e} (after {tries} attempts)", ctx)
                except (StepFailed, Refused) as e:
                    return self.fail(node, str(e), ctx)
            self.db.execute("BEGIN")
            done = self.get("completed", []); done.append(node); self.put("completed", done)
            if spec.get("pivot"): self.put("pivot_passed", True)
            nxt = self.next_node(node, out)
            self.event("node_done", node, out=out, next=nxt); self.put("checkpoint", nxt)
            self.db.execute("COMMIT")
            node = nxt
        self.put("status", "done"); self.event("finished", node); return "done"

    def fail(self, node, why, ctx):
        self.event("failed", node, error=why)
        if self.get("pivot_passed"):                        # past the point of no return: forward only
            self.put("status", "parked"); self.put("checkpoint", node)
            self.put("dead_letter", {"node": node, "error": why, "action": "fix the cause, then resume forward"})
            self.event("parked", node); return "parked"
        for done in reversed(self.get("completed", [])):     # before the pivot: compensate in reverse
            comp = self.wf["nodes"][done].get("compensate")
            if not comp: continue
            tries = 0
            while True:
                try:
                    self.comps[comp](self, ctx); self.event("compensated", done, by=comp); break
                except Unavailable as e:
                    tries += 1; self.event("transient", done, error=str(e), attempt=tries, compensating=True)
                    if tries <= 3: continue
                    why2 = f"{e} after {tries} attempts"
                except Refused as e:
                    why2 = str(e)
                self.put("status", "stuck")
                self.put("dead_letter", {"node": done, "compensation": comp, "error": why2,
                                         "action": "a person must finish this undo by hand; the run will not guess"})
                self.event("stuck", done, by=comp, error=why2); return "stuck"
        self.put("status", "compensated"); self.event("saga_compensated", node); return "compensated"

    def close(self): self.db.close()

    def resolve(self, choice, by):
        rec = self.get("interrupt"); rec["resolution"] = {"choice": choice, "by": by}
        self.put("interrupt", rec); self.put("resolution", choice); self.put("status", "running")
        self.event("resolved", self.get("checkpoint"), choice=choice, by=by)

    def summary(self):
        counts = dict(self.db.execute("SELECT type, COUNT(*) FROM events GROUP BY type").fetchall())
        eff = dict(self.db.execute("SELECT status, COUNT(*) FROM effects GROUP BY status").fetchall())
        return {"status": self.get("status"), "events": counts, "effects": eff}
