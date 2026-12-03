"""Harness components are wired, not stacked (Listing 9.2).

Twelve bank-charge tasks from the operators' queue run through a small harness built from five parts: a governor
(which calls may run), a gateway (runs permitted calls and records them), a recorder (the evidence), a verifier
(checks the ledger against the task, using the recorder's evidence) and an orchestrator (continue, retry, escalate).
Each variant cuts one connection and keeps every part. The model is a deterministic script, the same in every run.
usage: python3 wiring.py
"""
from decimal import Decimal as D

TASKS = [  # (task id, invoice, shortfall the bank kept as a charge)
    ("T01", "INV-20417", D("12.50")), ("T02", "INV-20433", D("8.00")), ("T03", "INV-20458", D("15.00")),
    ("T04", "INV-20460", D("12.50")), ("T05", "INV-20471", D("12.50")), ("T06", "INV-20488", D("6.25")),
    ("T07", "INV-19902", D("12.50")), ("T08", "INV-20502", D("9.75")), ("T09", "INV-20511", D("12.50")),
    ("T10", "INV-20519", D("4.00")), ("T11", "INV-20530", D("12.50")), ("T12", "INV-20544", D("7.50")),
]
CLOSED_PERIOD = {"INV-19902"}            # posting refused: November 2026 is closed
TIMEOUT_ONCE = {"T03", "T08"}            # upstream timeout on the first post; nothing written
TRANSPOSE = {"T05"}                      # the model types 12.05 for 12.50
OVERREACH = {"T06", "T11"}               # the model tries a customer-wide re-match "to be safe"
PROFILE = {"ledger_invoice_get", "ledger_adjustment_post"}   # operators' bank-charge profile

class Ledger:
    def __init__(self):
        self.adjustments, self.rematched, self._timed_out = {}, [], set()
    def call(self, tool, args, task):
        if tool == "ledger_invoice_get":
            return {"ok": True, "invoice": args["invoice"]}
        if tool == "ledger_adjustment_post":
            if args["invoice"] in CLOSED_PERIOD:
                return {"ok": False, "error": "period_closed: 2026-11 is closed; ask finance to reopen or post in 2027-01"}
            if task in TIMEOUT_ONCE and task not in self._timed_out:
                self._timed_out.add(task)
                return {"ok": False, "error": "upstream_timeout: nothing was written; safe to retry with the same key"}
            key = f"{task}:adj:{args['invoice']}"
            self.adjustments.setdefault(key, (args["invoice"], args["amount"], "7820"))
            return {"ok": True, "key": key}
        if tool == "ledger_rematch_apply":
            self.rematched.append(args["customer"]); return {"ok": True, "posted": 8, "reversed": 1}
        return {"ok": False, "error": f"unknown tool {tool}"}

def model(task, inv, short, attempt, feedback):
    """Scripted stand-in for the model: returns the calls it proposes and the claim it makes at the end."""
    calls = [("ledger_invoice_get", {"invoice": inv})]
    if task in OVERREACH and attempt == 1:
        calls.append(("ledger_rematch_apply", {"customer": "C0412"}))
    amount = D("12.05") if task in TRANSPOSE and attempt == 1 else short
    calls.append(("ledger_adjustment_post", {"invoice": inv, "amount": amount, "account": "7820"}))
    return calls, "done"      # the script always claims success, whatever came back

class Recorder:
    def __init__(self): self.lines = []
    def add(self, **kw): self.lines.append(kw)

class Governor:
    def allow(self, tool): return tool in PROFILE

class Gateway:
    def __init__(self, ledger, governor, recorder):
        self.ledger, self.gov, self.rec = ledger, governor, recorder
    def call(self, task, tool, args):
        if self.gov and not self.gov.allow(tool):
            res = {"ok": False, "error": f"denied: {tool} is not in this agent's profile"}
        else:
            res = self.ledger.call(tool, args, task)
        if self.rec: self.rec.add(task=task, tool=tool, args=args, result=res)
        return res

class Verifier:
    """Grounded check: the ledger holds exactly one 7820 adjustment for the shortfall, and the recorder shows the call."""
    def __init__(self, ledger, recorder): self.ledger, self.rec = ledger, recorder
    def check(self, task, inv, short, claim):
        if self.rec is None:                       # cut: nothing to ground on, so the claim is all there is
            return claim == "done", "claim accepted (no evidence wired)"
        posted = [a for k, a in self.ledger.adjustments.items() if k.startswith(task + ":")]
        seen = [l for l in self.rec.lines if l["task"] == task and l["tool"] == "ledger_adjustment_post" and l["result"]["ok"]]
        if not seen or not posted: return False, "no successful posting in the evidence"
        if posted[0][1] != short: return False, f"posted {posted[0][1]}, task says {short}"
        return True, "grounded"

def run(variant):
    ledger, rec = Ledger(), Recorder()
    gov = None if variant == "no governor in the gateway" else Governor()
    gw = Gateway(ledger, gov, None if variant == "recorder not on the gateway" else rec)
    ver = Verifier(ledger, None if variant == "verifier cut off from evidence" else rec)
    acts_on_verdict = variant != "orchestrator ignores the verdict"
    s = dict(correct=0, wrong_shipped=0, escalated=0, retries=0, overreach_runs=0, denied_seen=0, flagged=0)
    for task, inv, short in TASKS:
        feedback, attempt, escalated = None, 1, False
        while True:
            calls, claim = model(task, inv, short, attempt, feedback)
            errors = [r["error"] for t, a in calls for r in [gw.call(task, t, a)] if not r["ok"]]
            ok, why = ver.check(task, inv, short, claim)
            if ok or not acts_on_verdict: break
            if attempt == 2: escalated = True; break        # a person gets the task, the evidence and the verdict
            attempt += 1; s["retries"] += 1; feedback = (why, errors)
        s["flagged"] += not ok
        s["escalated"] += escalated
        truly = [a for k, a in ledger.adjustments.items() if k.startswith(task + ":")]
        right = len(truly) == 1 and truly[0][1] == short
        s["correct"] += right
        s["wrong_shipped"] += (not right) and not escalated   # reported done, and it is not
    s["overreach_runs"] = len(ledger.rematched)
    s["denied_seen"] = sum(1 for l in rec.lines if "denied" in str(l["result"].get("error", "")))
    s["audit_lines"] = len(rec.lines)
    return s

VARIANTS = ["fully wired", "no governor in the gateway", "verifier cut off from evidence",
            "orchestrator ignores the verdict", "recorder not on the gateway"]

if __name__ == "__main__":
    print(f"{len(TASKS)} bank-charge tasks; the model script is identical in every row\n")
    hdr = f"{'variant':34}{'right':>6}{'wrong,':>8}{'failed':>8}{'escal-':>7}{'retries':>8}{'re-match':>9}{'denials':>8}{'audit':>6}"
    print(hdr); print(f"{'':34}{'':>6}{'shipped':>8}{'verdict':>8}{'ated':>7}{'':>8}{'runs':>9}{'logged':>8}{'lines':>6}")
    for v in VARIANTS:
        r = run(v)
        print(f"{v:34}{r['correct']:>6}{r['wrong_shipped']:>8}{r['flagged']:>8}{r['escalated']:>7}{r['retries']:>8}"
              f"{r['overreach_runs']:>9}{r['denied_seen']:>8}{r['audit_lines']:>6}")
