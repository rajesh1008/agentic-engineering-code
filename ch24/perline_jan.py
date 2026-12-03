"""The January 2030 per-line prototype, written by an agent from its own overview of matching/ (MATCHING_OVERVIEW.md).
Each statement line is matched on its own, as an intraday feed would deliver it."""
import re
from calendar_uk import business_days_between

WINDOW, TOL = 7, 1

def norm(ref):
    r = re.sub(r"[^A-Z0-9]", "", (ref or "").upper())
    return r[3:] if r.startswith("INV") else r

def match_line(line, open_inv, customers):
    name = re.sub(r"[^A-Z]", "", line["payer_name"].upper())
    cid = next((c["id"] for c in customers.values() if name in c["payer_names"]), None)
    if not cid:
        return {"line": line["id"], "action": "hold", "invoices": [], "reason": "unknown payer"}
    mine = sorted([i for i in open_inv if i["customer"] == cid], key=lambda i: (i["due"], i["number"]))
    hit = [i for i in mine if i["number"] in norm(line["reference"])]
    if hit and abs(hit[0]["amount_p"] - line["amount_p"]) <= TOL:
        return {"line": line["id"], "action": "match", "invoices": [hit[0]["id"]], "reason": "reference"}
    if hit:
        return {"line": line["id"], "action": "part", "invoices": [hit[0]["id"]], "reason": "reference, amount differs"}
    cands = [i for i in mine if abs(i["amount_p"] - line["amount_p"]) <= TOL
             and business_days_between(i["due"], line["value_date"]) <= WINDOW]
    if len(cands) == 1:
        return {"line": line["id"], "action": "match", "invoices": [cands[0]["id"]], "reason": "amount and date"}
    if cands:
        return {"line": line["id"], "action": "hold", "invoices": [], "reason": "ambiguous"}
    return {"line": line["id"], "action": "unmatched", "invoices": [], "reason": "no candidate"}

def run(case):
    open_inv = [dict(i) for i in case["invoices"]]
    out = []
    for line in case["statement"]["lines"]:
        d = match_line(line, open_inv, case["customers"])
        out.append(d)
        if d["action"] == "match":
            open_inv = [i for i in open_inv if i["id"] not in d["invoices"]]
    return out
