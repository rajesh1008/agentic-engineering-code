"""Synthetic archive of anonymised statements, March 2027 - February 2030 (seeded). Every case is a full input:
the statement, the open invoices of the payers on it, the payer table and the habits table on that day."""
import random, datetime, json, os
from calendar_uk import HOLIDAYS, is_business_day, add_business_days, business_days_between

START, END = datetime.date(2027, 3, 1), datetime.date(2030, 2, 28)
FY_ENDS = [(3, 31), (12, 31), (3, 31), (6, 30), (12, 31), (3, 31)]
NAMES = ["HALDEN FOODS", "MEDWAY TIMBER", "VARSHA TEXTILES", "NORTHGATE PRINT", "ASHFORD DAIRY", "PENNINE TOOLS",
         "KAVERI EXPORTS", "LUNE MARINE", "CORBY PLASTICS", "TAMAR SEEDS", "OUSE BREWING", "DART FREIGHT"]

def build(seed=24):
    rnd = random.Random(seed)
    tenants = []
    for t in range(6):
        debtors = {}
        for k in range(10):
            cid = f"T{t}D{k:02d}"
            base = NAMES[(t * 10 + k) % len(NAMES)]
            debtors[cid] = {"id": cid, "payer_names": [base.replace(" ", "") + chr(65 + t) + chr(65 + k)], "fy_end": FY_ENDS[t],
                            "subscription": rnd.random() < 0.3, "account": f"40{t}{k}{rnd.randint(10000, 99999)}",
                            "delay": rnd.choice([0, 0, 0, 7, 10, 14])}
        tenants.append({"id": f"T{t}", "debtors": debtors, "invoices": [], "habits": {}, "next_no": 10000 + t * 100000})
    cases = []
    day = START
    line_no = 0
    while day <= END:
        if not is_business_day(day):
            day += datetime.timedelta(days=1); continue
        for t in tenants:
            # issue invoices
            for cid, d in t["debtors"].items():
                if rnd.random() < 0.12:
                    t["next_no"] += 1
                    amt = 49_900 if d["subscription"] else rnd.randint(5_000, 900_000)
                    due = add_business_days(day, rnd.choice([10, 20, 30]))
                    t["invoices"].append({"id": f"I{t['next_no']}", "number": str(t["next_no"]), "customer": cid,
                                          "amount_p": amt, "due": due.isoformat(), "settled": False})
            # habits learned by operators (a parent company paying for a subsidiary)
            if rnd.random() < 0.004:
                cid = rnd.choice(list(t["debtors"]))
                t["habits"][f"HOLDCO{rnd.randint(100, 999)}"] = cid
            lines, touched = [], set()
            payable = [i for i in t["invoices"] if not i["settled"] and -6 + t["debtors"][i["customer"]]["delay"] <= (day - datetime.date.fromisoformat(i["due"])).days <= 16 + t["debtors"][i["customer"]]["delay"]]
            rnd.shuffle(payable)
            for inv in payable[: rnd.randint(0, 5)]:
                if inv["settled"]:
                    continue
                d = t["debtors"][inv["customer"]]
                line_no += 1
                kind = rnd.choices(["ref", "longref", "amount", "group", "habit", "short", "noise"],
                                   [44, 6, 25, 9, 6, 5, 5])[0]
                payer, acct, amt, ref = d["payer_names"][0], d["account"], inv["amount_p"], f"INV-{inv['number']}"
                if kind == "amount":
                    g = rnd.randint(0, 10)
                    pool = [i for i in t["invoices"] if not i["settled"] and i["due"] <= day.isoformat()
                            and business_days_between(i["due"], day.isoformat()) == g]
                    if pool:
                        inv = rnd.choice(pool); d = t["debtors"][inv["customer"]]
                        payer, acct, amt = d["payer_names"][0], d["account"], inv["amount_p"]
                if kind == "longref":
                    ref = rnd.choice(["PAYMENT ", "REMITTANCE ", "BACS CREDIT REF ", "SUPPLIER PAYMENT ",
                                      f"BATCH {rnd.randint(10, 99)} ", f"REMITTANCE BATCH {rnd.randint(1000, 9999)} "]) + f"INV {inv['number']}"
                elif kind == "amount":
                    ref = rnd.choice(["", "SUPPLIER PAYMENT", "BACS"])
                elif kind == "habit" and t["habits"]:
                    acct, owner = rnd.choice(sorted(t["habits"].items()))
                    if owner != inv["customer"]:
                        continue
                    payer = "HOLDCO GROUP"
                elif kind == "short":
                    amt += rnd.choice([-1, 1])
                elif kind == "noise":
                    payer, acct, amt, ref = f"UNKNOWN {rnd.randint(1, 99)}", "0", rnd.randint(1000, 90000), "TRANSFER"
                if kind == "group":
                    sibs = sorted([i for i in t["invoices"] if i["customer"] == inv["customer"] and not i["settled"]],
                                  key=lambda i: (i["due"], i["number"]))[:2]
                    if len(sibs) < 2:
                        continue
                    total = sum(i["amount_p"] for i in sibs)
                    cut = rnd.randint(total // 4, total * 3 // 4)
                    for part in (cut, total - cut):
                        line_no += 1
                        lines.append({"id": f"L{line_no}", "payer_name": payer, "payer_account": acct, "amount_p": part,
                                      "reference": "", "value_date": day.isoformat()})
                    for i in sibs:
                        i["settled"] = True; touched.add(i["customer"])
                    continue
                value_date = day.isoformat()
                if kind == "amount":
                    gap = business_days_between(inv["due"], value_date)
                    if inv["due"] > value_date or gap > 10:
                        ref = f"INV-{inv['number']}"          # paid early or very late: payers quote the invoice
                lines.append({"id": f"L{line_no}", "payer_name": payer, "payer_account": acct, "amount_p": amt,
                              "reference": ref, "value_date": value_date})
                if kind != "noise":
                    inv["settled"] = True
                touched.add(inv["customer"])
            if lines:
                stmt = {"id": f"S{t['id']}-{day.isoformat()}", "tenant": t["id"], "date": day.isoformat(), "lines": lines}
                # open invoices at statement time: not closed on an earlier day, for the payers on this statement
                snap = [dict(i, settled=False) for i in t["invoices"]
                        if i["customer"] in touched and not i.get("_closed_before")]
                snap = [{k: v for k, v in i.items() if not k.startswith("_")} for i in snap]
                cases.append({"statement": stmt, "invoices": snap, "customers": t["debtors"], "habits": dict(t["habits"])})
                for i in t["invoices"]:
                    if i["settled"]:
                        i["_closed_before"] = True
        day += datetime.timedelta(days=1)
    return cases

if __name__ == "__main__":
    cs = build()
    print(len(cs), "statements", sum(len(c["statement"]["lines"]) for c in cs), "lines")
