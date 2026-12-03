#!/usr/bin/env python3
"""Listing 8.3: the same 40 faulty tool calls against the same server, with the error written four ways.

The repairing agent is scripted, not a model. It reads the error text and can fix an argument only when it can tell
WHICH argument is wrong and WHAT form would be right, either from the message or from a short list of priors that any
model brings (dates are usually ISO; IDs mentioned in the task belong in the call). With nothing to go on it retries the
same call once, applies its priors once, then gives up and reports failure. Up to four calls per task.
"""
import json, re, random
from client import Client

TASKS = []   # (description, tool, the arguments the agent first sends, facts the task text gives it)
rnd = random.Random(80)
CUST = ["C0412", "C0388", "C0291", "C0507", "C0133"]
for i in range(10):    # dates in UK order
    c, d = rnd.choice(CUST), rnd.randrange(1, 20)
    TASKS.append(("uk_date", "ledger_statement_lines_search",
                  {"customer_id": c, "date_from": f"{d:02d}/12/2026", "date_to": "2026-12-31"}, {"customer_id": c}))
for i in range(8):     # invoice IDs as people type them
    n = rnd.randrange(20401, 20446)
    TASKS.append(("id_format", "ledger_invoice_get", {"invoice_id": rnd.choice([f"inv{n}", f"INV{n}", f"inv-{n}", f"{n}"])}, {}))
for i in range(8):     # customer omitted although the task names it
    c = rnd.choice(CUST)
    TASKS.append(("missing", "ledger_statement_lines_search", {"date_from": "2026-12-01", "date_to": "2026-12-31"}, {"customer_id": c}))
for i in range(8):     # asking for everything at once
    c = rnd.choice(CUST)
    TASKS.append(("limit", "ledger_statement_lines_search",
                  {"customer_id": c, "date_from": "2026-12-01", "date_to": "2026-12-31", "limit": rnd.choice([100, 200, 500])}, {"customer_id": c}))
for i in range(6):     # status in the user's words
    c = rnd.choice(CUST)
    TASKS.append(("enum", "ledger_statement_lines_search",
                  {"customer_id": c, "date_from": "2026-12-01", "date_to": "2026-12-31", "status": rnd.choice(["Unmatched", "open", "unpaid"])},
                  {"customer_id": c}))

def toks(s): return max(1, len(s) // 4)

def iso(v):
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", v)
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else v

def repair(text, args, facts, attempt):
    """Return new arguments, or None to give up. Only uses what the text says, plus priors."""
    a = dict(args)
    # which argument? named in quotes after 'argument', or a required-property line, or the echoed value
    field = None
    m = re.search(r"argument '(\w+)'", text) or re.search(r"'(\w+)' is a required property", text)
    if m: field = m[1]
    else:   # match the value echoed in the headline line of the error, not anywhere in the text
        head = next((l for l in text.splitlines() if "Error" in l and "Traceback" not in l), text)
        for k, v in args.items():
            if json.dumps(v) in head or repr(v) in head: field = k
    fixed = False
    if field:
        v = a.get(field)
        if "YYYY-MM-DD" in text or "is not a 'date'" in text: a[field] = iso(v); fixed = True
        elif "^INV-" in text or "INV-\\\\d" in text:
            a[field] = "INV-" + re.sub(r"\D", "", v); fixed = True
        elif "required" in text.lower() and field in facts: a[field] = facts[field]; fixed = True
        elif re.search(r"at most (\d+)|maximum of (\d+)", text):
            m = re.search(r"at most (\d+)|maximum of (\d+)", text); a[field] = int(m[1] or m[2]); fixed = True
        elif re.search(r"one of", text):
            opts = re.findall(r"[a-z]+", text.split("one of", 1)[1].split(".")[0].split("\n")[0])
            want = {"unpaid": "unmatched", "open": "unmatched"}.get(v.lower(), v.lower())
            if want in opts: a[field] = want; fixed = True
    if fixed: return a
    if attempt == 1: return a                         # nothing to go on: try the same call again
    if attempt == 2:                                  # apply priors to everything
        for k, v in list(a.items()):
            if isinstance(v, str): a[k] = iso(v)
        for k, v in facts.items(): a.setdefault(k, v)
        return a
    return None

def bench(style):
    c = Client("--errors", style, audit=f"audit_errors_{style}.jsonl")
    out = {"recovered": 0, "gave_up": 0, "silent_wrong": 0, "calls": 0, "error_tokens": 0, "repeats": 0}
    for kind, tool, args, facts in TASKS:
        a, prev, attempt = dict(args), None, 0
        while True:
            r = c.call(tool, **a)["result"]; out["calls"] += 1
            text = r["content"][0]["text"]
            if not r["isError"]:
                if style == "swallow" and attempt == 0: out["silent_wrong"] += 1
                else: out["recovered"] += 1
                break
            out["error_tokens"] += toks(text); attempt += 1
            nxt = repair(text, a, facts, attempt) if attempt < 4 else None
            if nxt is None: out["gave_up"] += 1; break
            if nxt == a: out["repeats"] += 1
            a = nxt
    c.close()
    return out

if __name__ == "__main__":
    print(f"40 faulty calls: {', '.join(f'{k} {sum(1 for t in TASKS if t[0] == k)}' for k in ['uk_date', 'id_format', 'missing', 'limit', 'enum'])}\n")
    print(f"{'error style':<10} {'recovered':>9} {'gave up':>8} {'wrong, unaware':>15} {'calls':>6} {'repeats':>8} {'error tokens':>13}")
    res = {}
    for style in ("swallow", "terse", "trace", "friendly"):
        o = res[style] = bench(style)
        print(f"{style:<10} {o['recovered']:>9} {o['gave_up']:>8} {o['silent_wrong']:>15} {o['calls']:>6} {o['repeats']:>8} {o['error_tokens']:>13}")
    json.dump(res, open("errors_out.json", "w"), indent=1)
