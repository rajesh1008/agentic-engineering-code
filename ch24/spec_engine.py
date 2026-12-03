"""matching-core v2: the engine regenerated from spec.json. Pure functions, no module state; the spec is data,
so a mutation of the spec is a mutation of the engine."""
import re, json, datetime, os
from calendar_uk import HOLIDAYS, business_days_between

HERE = os.path.dirname(os.path.abspath(__file__))
FOSSIL = {h for h in HOLIDAYS if h < "2020"}

def load(path=os.path.join(HERE, "spec.json")):
    with open(path) as f:
        return json.load(f)

def norm(ref, spec):
    r = re.sub(r"[^A-Z0-9]", "", (ref or "").upper())
    p = spec["reference"]["strip_prefix"]
    if p and r.startswith(p):
        r = r[len(p):]
    lim = spec["reference"]["field_limit"]
    return r[:lim] if lim else r

def identify(line, customers, habits, spec):
    name = re.sub(r"[^A-Z]", "", line["payer_name"].upper())
    for c in customers.values():
        if name in c["payer_names"]:
            return c["id"], "name"
    if spec["identify"]["habits"] and line["payer_account"] in habits:
        return habits[line["payer_account"]], "habit"
    return None, None

def order_key(number, spec):
    # D-10: the 2016 engine compares invoice numbers as strings ("9999" sorts after "10000")
    return int(number) if spec.get("invoice_order") == "integer" else number

def in_year_end(value_date, fy_end, days):
    v = datetime.date.fromisoformat(value_date)
    end = datetime.date(v.year, *fy_end)
    return 0 <= (end - v).days < days

def match_statement(case, spec):
    lines, customers, habits = case["statement"]["lines"], case["customers"], case["habits"]
    cal = FOSSIL if spec["amount_only"]["calendar"] == "fossil-2019" else HOLIDAYS
    who = {l["id"]: identify(l, customers, habits, spec) for l in lines}
    groups = {}
    for l in lines:
        if who[l["id"]][0]:
            groups.setdefault((who[l["id"]][0], l["value_date"]), []).append(l)
    done, out = set(), []
    open_inv = [i for i in case["invoices"] if not i.get("settled")]
    def dec(l, action, invs, reason):
        out.append({"line": l["id"], "action": action, "invoices": invs, "reason": reason})
    for l in lines:
        if l["id"] in done:
            continue
        cid, how = who[l["id"]]
        if not cid:
            dec(l, "hold", [], "unknown payer"); continue
        mine = sorted([i for i in open_inv if i["customer"] == cid and i["id"] not in done], key=lambda i: (i["due"], order_key(i["number"], spec)))
        hit = [i for i in mine if i["number"] in norm(l["reference"], spec)]
        if hit:
            inv = hit[0]
            if abs(inv["amount_p"] - l["amount_p"]) <= spec["reference"]["tolerance_p"]:
                dec(l, "match", [inv["id"]], "reference" + ("" if how == "name" else "+habit"))
                done |= {inv["id"], l["id"]}
            else:
                dec(l, "part", [inv["id"]], "reference, amount differs"); done.add(l["id"])
            continue
        g = [x for x in groups.get((cid, l["value_date"]), []) if x["id"] not in done]
        if spec["payer_day_group"]["enabled"] and len(g) > 1:
            total, run, picked = sum(x["amount_p"] for x in g), 0, []
            for inv in mine:
                run += inv["amount_p"]; picked.append(inv)
                if abs(run - total) <= spec["payer_day_group"]["tolerance_p_per_line"] * len(g):
                    for x in g:
                        dec(x, "match", [p["id"] for p in picked], "payer-day group"); done.add(x["id"])
                    done |= {p["id"] for p in picked}
                    break
                if run > total:
                    break
            if l["id"] in done:
                continue
        if spec["year_end_hold_days"] and in_year_end(l["value_date"], customers[cid]["fy_end"], spec["year_end_hold_days"]):
            dec(l, "hold", [], "year-end review"); continue
        a = spec["amount_only"]
        cands = [i for i in mine if abs(i["amount_p"] - l["amount_p"]) <= a["tolerance_p"]
                 and business_days_between(i["due"], l["value_date"], cal) <= a["window_business_days"]]
        if len(cands) == 1:
            dec(l, "match", [cands[0]["id"]], "amount and date"); done |= {cands[0]["id"], l["id"]}
        elif cands:
            dec(l, "hold", [], "ambiguous")
        else:
            dec(l, "unmatched", [], "no candidate")
    return out
