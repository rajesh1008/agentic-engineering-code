# ledgerd/matching/engine.py -- statement matching core (lab condensation)
# Written 2016. Owner: N. Bhatt (left 2022). Do not reformat: CHAPS export diffs depend on order.
import re
import datetime

DATE_WINDOW = 7          # business days either side of due date
TOLERANCE_PENCE = 1      # per line
REF_FIELD_LIMIT = 18     # 2016 bank reference field length
ENABLE_FUZZY_V2 = False  # settings.MATCHING_FUZZY_V2, switched off March 2018
YEAR_END_DAYS = 3        # last N calendar days of a customer's financial year

UK_HOLIDAYS = [
    "2016-01-01", "2016-03-25", "2016-03-28", "2016-05-02", "2016-05-30", "2016-08-29", "2016-12-26", "2016-12-27",
    "2017-01-02", "2017-04-14", "2017-04-17", "2017-05-01", "2017-05-29", "2017-08-28", "2017-12-25", "2017-12-26",
    "2018-01-01", "2018-03-30", "2018-04-02", "2018-05-07", "2018-05-28", "2018-08-27", "2018-12-25", "2018-12-26",
    "2019-01-01", "2019-04-19", "2019-04-22", "2019-05-06", "2019-05-27", "2019-08-26", "2019-12-25", "2019-12-26",
]

HABITS = {}       # payer account -> customer id, learned from operators' manual matches (see learn_habit)
_PAYER_DAY = {}   # (customer, value_date) -> [line ids]; module-level, rebuilt per statement


def _d(s):
    return datetime.date.fromisoformat(s)


def normalise_ref(ref):
    r = re.sub(r"[^A-Z0-9]", "", (ref or "").upper())
    if r.startswith("INV"):
        r = r[3:]
    return r[:REF_FIELD_LIMIT]


def business_days_between(a, b):
    a, b = _d(a), _d(b)
    if a > b:
        a, b = b, a
    n, day = 0, a
    while day < b:
        day += datetime.timedelta(days=1)
        if day.weekday() < 5 and day.isoformat() not in UK_HOLIDAYS:
            n += 1
    return n


def learn_habit(payer_account, customer_id):
    HABITS[payer_account] = customer_id


def identify(line, customers):
    name = re.sub(r"[^A-Z]", "", line["payer_name"].upper())
    for c in customers.values():
        if name in c["payer_names"]:
            return c["id"], "name"
    if line["payer_account"] in HABITS:
        return HABITS[line["payer_account"]], "habit"                                                 # B:habit
    return None, None


def match_by_cheque_number(line, invoices):
    # cheques stopped being imported in 2017
    for inv in invoices:
        if inv.get("cheque_no") and inv["cheque_no"] == line.get("cheque_no"):
            return inv
    return None


def _year_end(value_date, fy_end):
    v = _d(value_date)
    month, day = fy_end
    end = datetime.date(v.year, month, day)
    return 0 <= (end - v).days < YEAR_END_DAYS


def match_statement(statement, invoices, customers):
    """Match every line of one statement. Returns a list of decisions."""
    global _PAYER_DAY
    _PAYER_DAY = {}
    decisions = []
    done = set()
    open_inv = [i for i in invoices if not i.get("settled")]
    who = {}
    for line in statement["lines"]:
        cid, how = identify(line, customers)
        who[line["id"]] = (cid, how)
        if cid:
            _PAYER_DAY.setdefault((cid, line["value_date"]), []).append(line)
    for line in statement["lines"]:
        if line["id"] in done:
            continue
        cid, how = who[line["id"]]
        if not cid:
            decisions.append({"line": line["id"], "action": "hold", "invoices": [], "reason": "unknown payer"})
            continue
        mine = sorted([i for i in open_inv if i["customer"] == cid and i["id"] not in done],
                      key=lambda i: (i["due"], i["number"]))
        ref = normalise_ref(line["reference"])
        hit = [i for i in mine if i["number"] in ref]
        if hit:
            inv = hit[0]                                                                              # B:ref
            if abs(inv["amount_p"] - line["amount_p"]) <= TOLERANCE_PENCE:
                decisions.append({"line": line["id"], "action": "match", "invoices": [inv["id"]],
                                  "reason": "reference" + ("" if how == "name" else "+habit")})
                done.add(inv["id"]); done.add(line["id"])
                continue
            decisions.append({"line": line["id"], "action": "part", "invoices": [inv["id"]], "reason": "reference, amount differs"})
            done.add(line["id"])
            continue
        group = [l for l in _PAYER_DAY.get((cid, line["value_date"]), []) if l["id"] not in done]
        if len(group) > 1:
            total = sum(l["amount_p"] for l in group)                                                 # B:payer_day
            run, picked = 0, []
            for inv in mine:
                run += inv["amount_p"]
                picked.append(inv)
                if abs(run - total) <= TOLERANCE_PENCE * len(group):
                    for l in group:
                        decisions.append({"line": l["id"], "action": "match", "invoices": [p["id"] for p in picked],
                                          "reason": "payer-day group"})
                        done.add(l["id"])
                    for p in picked:
                        done.add(p["id"])
                    break
                if run > total:
                    break
            if line["id"] in done:
                continue
        if ENABLE_FUZZY_V2:
            pass                                                                                      # B:fuzzy_v2
        if _year_end(line["value_date"], customers[cid]["fy_end"]):
            decisions.append({"line": line["id"], "action": "hold", "invoices": [], "reason": "year-end review"})  # B:year_end
            continue
        cands = [i for i in mine if abs(i["amount_p"] - line["amount_p"]) <= TOLERANCE_PENCE
                 and business_days_between(i["due"], line["value_date"]) <= DATE_WINDOW]
        if len(cands) == 1:
            decisions.append({"line": line["id"], "action": "match", "invoices": [cands[0]["id"]], "reason": "amount and date"})  # B:amount_only
            done.add(cands[0]["id"]); done.add(line["id"])
        elif len(cands) > 1:
            decisions.append({"line": line["id"], "action": "hold", "invoices": [], "reason": "ambiguous"})
        else:
            decisions.append({"line": line["id"], "action": "unmatched", "invoices": [], "reason": "no candidate"})
    return decisions

