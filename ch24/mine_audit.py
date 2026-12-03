"""Outside-in: recover matching rules from the decision log alone (inputs + decisions), never reading the engine.
Rules are fitted on Mar 2027-Feb 2029 and checked on the held-out year Mar 2029-Feb 2030."""
import re, json, collections
import corpus, replay
from calendar_uk import HOLIDAYS, business_days_between

FOSSIL = {h for h in HOLIDAYS if h < "2020"}
SPLIT = "2029-03-01"

def norm_full(ref):
    r = re.sub(r"[^A-Z0-9]", "", (ref or "").upper())
    return r[3:] if r.startswith("INV") else r

def rows(cases, gold):
    for case, g in zip(cases, gold):
        lines = {l["id"]: l for l in case["statement"]["lines"]}
        inv = {i["id"]: i for i in case["invoices"]}
        for d in g["decisions"]:
            yield case, lines[d["line"]], d, inv

def fit(sel):
    f = collections.defaultdict(list)
    for case, l, d, inv in sel:
        cust = case["customers"]
        if d["reason"].startswith("reference") and d["action"] == "match":
            i = inv[d["invoices"][0]]
            f["ref_tol"].append(abs(i["amount_p"] - l["amount_p"]))
            f["ref_end_matched"].append(norm_full(l["reference"]).find(i["number"]) + len(i["number"]))
        if d["reason"] == "amount and date":
            i = inv[d["invoices"][0]]
            f["win_full"].append(business_days_between(i["due"], l["value_date"], HOLIDAYS))
            f["win_fossil"].append(business_days_between(i["due"], l["value_date"], FOSSIL))
            pos = norm_full(l["reference"]).find(i["number"])
            if pos >= 0:
                f["ref_end_missed"].append(pos + len(i["number"]))
        if d["action"] in ("unmatched",) or d["reason"] == "no candidate":
            for i in inv.values():
                if abs(i["amount_p"] - l["amount_p"]) <= 1:
                    f["rej_full"].append(business_days_between(i["due"], l["value_date"], HOLIDAYS))
                    f["rej_fossil"].append(business_days_between(i["due"], l["value_date"], FOSSIL))
        if d["action"] == "match":
            names = {n for c in cust.values() for n in c["payer_names"]}
            if re.sub(r"[^A-Z]", "", l["payer_name"].upper()) not in names:
                f["habit_accounts"].append(l["payer_account"])
        if d["reason"] == "payer-day group":
            f["group_lines"].append(l["id"])
        if d["reason"] == "year-end review":
            f["year_end"].append(l["value_date"][5:])
    return f

def show(label, f):
    print(f"== {label}")
    print(f"  reference tolerance: max |line - invoice| on reference matches = {max(f['ref_tol'])}p "
          f"({collections.Counter(f['ref_tol'])[1]} of {len(f['ref_tol'])} at 1p)")
    print(f"  reference field: invoice number ends by char {max(f['ref_end_matched'])} when matched by reference; "
          f"ends at char >= {min(f['ref_end_missed'] or [0])} when it was in the reference but not used ({len(f['ref_end_missed'])} lines)")
    for cal in ("full", "fossil"):
        m, r = max(f["win_" + cal]), min(f["rej_" + cal] or [99])
        print(f"  date window, {cal:6s} calendar: matched up to {m} business days, rejected from {r} -> "
              f"{'consistent' if m < r else 'CONTRADICTED'}")
    print(f"  matched lines whose payer name is no customer's: {len(f['habit_accounts'])} "
          f"from {len(set(f['habit_accounts']))} payer accounts")
    print(f"  lines matched as a same-payer same-day group: {len(f['group_lines'])}")
    print(f"  year-end holds: {len(f['year_end'])} on days {sorted(set(f['year_end']))}")

if __name__ == "__main__":
    cases = corpus.build(); gold = replay.load_gold(cases)
    allrows = list(rows(cases, gold))
    show("fitted on Mar 2027 - Feb 2029", fit([r for r in allrows if r[1]["value_date"] < SPLIT]))
    show("held out: Mar 2029 - Feb 2030", fit([r for r in allrows if r[1]["value_date"] >= SPLIT]))
