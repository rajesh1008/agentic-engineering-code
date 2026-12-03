"""Listing 17.3: a durable background runner (Kestrel's kbg), and the naive runner it replaced.

Each item is one report to migrate. Steps: edit (model turns, metered), snapshot check, open_pr (side effect),
comment on the ticket (side effect). Both runners meter every turn per ITEM and spend against budgets that THROW.
  naive:   keeps progress in memory and writes done.json after each item.
  durable: three kinds of state, after Koenigstein (2026, Ch 2):
           checkpoint.json  where to continue (overwritten),
           events.jsonl     what happened (append-only; a snapshot every 5 events bounds the replay),
           effects.db       side effects reserved under an idempotency key BEFORE the call, committed after
                            (sqlite UNIQUE key; a reserved-but-uncommitted effect is reconciled, never repeated blind).
CRASH_AT=item:step makes the process SIGKILL itself straight after that step's side effect returns.
Run: python3 kbg.py run naive|durable DIR   (crash_demo.py drives the crash and the resume)"""
import json, os, sys, signal, sqlite3, statistics
from reports import reports
from codehost import CodeHost
from cost_model import FIXED, BEARINGS, PER_TURN_IN, PER_TURN_OUT, PRICE_IN, PRICE_OUT

class BudgetExceeded(Exception): pass

class Budget:
    """After Johnson, Harness Engineering, Ch 40: a ceiling that raises, not a log line."""
    def __init__(self, cap, parent=None): self.cap, self.spent, self.parent = cap, 0.0, parent
    def spend(self, amount):
        if self.parent: self.parent.spend(amount)                     # the run budget sees every item's spend
        if self.spent + amount > self.cap:
            raise BudgetExceeded(f"cap £{self.cap:.2f} exceeded: £{self.spent:.2f} + £{amount:.2f}")
        self.spent += amount

ITEM_CAP, RUN_CAP, POISON_FACTOR = 6.00, 40.00, 3.0
TICKET = "KES-1204"

PER_TURN_KBG = 1_200   # kbg sessions see digests only (Ch 15), so context grows more slowly than in cost_model.py
def turn_cost(t):  # turn t of a fresh session: the prefix, the bearings and everything added so far is re-read
    return ((FIXED + BEARINGS + t * PER_TURN_KBG) * PRICE_IN + PER_TURN_OUT * PRICE_OUT) / 1e6

def slice_():
    R = reports(); names = [r for r in R if not r["name"].startswith("report_")]
    return names + [r for r in R if r["name"].startswith("report_")][:2]           # 12 reports: Divya's slice C

def edit(item, budget, meter):
    """The scripted agent: needs item['turns'] turns; the poison item never converges."""
    need = 10**6 if item["poison"] else item["turns"]
    for t in range(need):
        c = turn_cost(t); budget.spend(c); meter[item["name"]] = meter.get(item["name"], 0) + c
    return True

def maybe_crash(item, step):
    if os.environ.get("CRASH_AT") == f"{item}:{step}":
        print(f"  !! SIGKILL after {item}:{step}", flush=True); os.kill(os.getpid(), signal.SIGKILL)

# ---------------- naive -----------------------------------------------------------------------------------------
def run_naive(d):
    host = CodeHost(f"{d}/codehost.json"); donef = f"{d}/done.json"
    done = json.load(open(donef)) if os.path.exists(donef) else []
    meter = json.load(open(f"{d}/meter.json")) if os.path.exists(f"{d}/meter.json") else {}
    run = Budget(RUN_CAP, None); run.spent = sum(meter.values())
    for item in slice_():
        n = item["name"]
        if n in done: continue
        try:
            edit(item, Budget(ITEM_CAP, run), meter)
        except BudgetExceeded as e:
            print(f"  item {n} failed: {e}"); done.append(n); continue
        finally:
            json.dump(meter, open(f"{d}/meter.json", "w"))
        host.open_pr(f"kbg/{n}", f"Migrate {n} to ReportSpec"); maybe_crash(n, "open_pr")
        host.comment(TICKET, f"{n}: PR opened"); maybe_crash(n, "comment")
        done.append(n); json.dump(done, open(donef, "w"))
    return meter

# ---------------- durable ---------------------------------------------------------------------------------------
class Store:
    def __init__(self, d):
        self.d = d; self.db = sqlite3.connect(f"{d}/effects.db", isolation_level=None)
        self.db.execute("create table if not exists effects (key text primary key, kind text, status text, result integer)")
    def append(self, ev):
        with open(f"{self.d}/events.jsonl", "a") as f: f.write(json.dumps(ev) + "\n"); f.flush(); os.fsync(f.fileno())
        n = sum(1 for _ in open(f"{self.d}/events.jsonl"))
        if n % 5 == 0: self.snapshot(n)
    def fold(self, state, ev):
        if ev["type"] == "cost": state["meter"][ev["item"]] = state["meter"].get(ev["item"], 0) + ev["gbp"]
        if ev["type"] == "step": state["steps"].setdefault(ev["item"], []).append(ev["step"])
        if ev["type"] == "item_failed": state["failed"].append(ev["item"])
        return state
    def snapshot(self, n):
        st = self.rebuild(); st["at"] = n
        tmp = f"{self.d}/snapshot.json.tmp"; json.dump(st, open(tmp, "w")); os.replace(tmp, f"{self.d}/snapshot.json")
    def rebuild(self):
        st, start = {"meter": {}, "steps": {}, "failed": [], "at": 0}, 0
        if os.path.exists(f"{self.d}/snapshot.json"):
            st = json.load(open(f"{self.d}/snapshot.json")); start = st["at"]
        replayed = 0
        if os.path.exists(f"{self.d}/events.jsonl"):
            for i, line in enumerate(open(f"{self.d}/events.jsonl")):
                if i < start: continue
                st = self.fold(st, json.loads(line)); replayed += 1
        st["replayed"] = replayed
        return st
    def checkpoint(self, item, step):
        tmp = f"{self.d}/checkpoint.json.tmp"; json.dump({"item": item, "next": step}, open(tmp, "w"))
        os.replace(tmp, f"{self.d}/checkpoint.json")
    def effect(self, key, kind, call, reconcile):
        """Reserve, call, commit. A reservation found without a commit means a crash between call and commit:
        ask the world whether the call landed (reconcile) before deciding to call again."""
        row = self.db.execute("select status, result from effects where key=?", (key,)).fetchone()
        if row and row[0] == "committed": return row[1], "reused"
        if row and row[0] == "reserved":
            found = reconcile()
            if found is not None:
                self.db.execute("update effects set status='committed', result=? where key=?", (found, key))
                return found, "reconciled"
        else:
            self.db.execute("insert into effects values (?, ?, 'reserved', null)", (key, kind))
        result = call()
        self.db.execute("update effects set status='committed', result=? where key=?", (result, key))
        return result, "called"

def run_durable(d):
    host, s = CodeHost(f"{d}/codehost.json"), Store(d)
    st = s.rebuild(); print(f"  rebuilt state: snapshot at event {st['at']}, replayed {st['replayed']} events")
    run = Budget(RUN_CAP); run.spent = sum(st["meter"].values())
    for item in slice_():
        n = item["name"]; done_steps = st["steps"].get(n, [])
        if n in st["failed"] or "comment" in done_steps: continue
        if "edit" not in done_steps:
            s.checkpoint(n, "edit"); meter = {}
            try:
                edit(item, Budget(ITEM_CAP, run), meter)
            except BudgetExceeded as e:
                s.append({"type": "cost", "item": n, "gbp": round(meter.get(n, 0), 4)})
                s.append({"type": "item_failed", "item": n, "why": str(e)}); st["failed"].append(n)
                print(f"  item {n} failed: {e}"); continue
            s.append({"type": "cost", "item": n, "gbp": round(meter[n], 4)}); s.append({"type": "step", "item": n, "step": "edit"})
        key = f"{TICKET}:{n}:open_pr"
        if "open_pr" not in done_steps:
            s.checkpoint(n, "open_pr")
            pr, how = s.effect(key, "open_pr", lambda: (host.open_pr(f"kbg/{n}", f"Migrate {n} to ReportSpec"), maybe_crash(n, "open_pr"))[0],
                               lambda: host.find_pr(f"kbg/{n}"))
            if how != "called": print(f"  {n}: open_pr {how} (PR #{pr}), not repeated")
            s.append({"type": "step", "item": n, "step": "open_pr", "pr": pr})
        s.checkpoint(n, "comment")
        text = f"{n}: PR opened"
        _, how = s.effect(f"{TICKET}:{n}:comment", "comment", lambda: (host.comment(TICKET, text), maybe_crash(n, "comment"))[0],
                          lambda: host.find_comment(TICKET, text))
        s.append({"type": "step", "item": n, "step": "comment"})
    return s.rebuild()["meter"]

def report(meter):
    med = statistics.median(meter.values())
    for n, c in sorted(meter.items(), key=lambda kv: -kv[1])[:3]:
        flag = f"  <- POISON: {c/med:.1f}x the median" if c > POISON_FACTOR * med else ""
        print(f"    {n:22} £{c:5.2f}{flag}")
    print(f"    ... {len(meter)} items, total £{sum(meter.values()):.2f}, median £{med:.2f}")

if __name__ == "__main__":
    mode, d = sys.argv[2], sys.argv[3]; os.makedirs(d, exist_ok=True)
    m = run_naive(d) if mode == "naive" else run_durable(d)
    print("  per-item cost, top 3:"); report(m)
