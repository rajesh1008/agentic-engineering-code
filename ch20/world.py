"""A small, deterministic world of bank statements for Chapter 20's labs.

Twelve fictional banks, each with its own statement format; about 940 statements from January 2027 to January
2029. Every statement carries an opening balance, lines and a closing balance, so it can be reconciled. A format
is a spec (a dict); `parse` turns raw text into lines under a spec; `reconcile` checks a parse the way Kestrel's
reconciliation does: balances, line count, dates inside the period, no parse errors.
Nothing here calls a network or a model. Standard library only."""
import hashlib
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation


def u(*key):
    """Deterministic uniform [0, 1) from any key: the same key always gives the same number."""
    h = hashlib.sha256("|".join(map(str, key)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


def pick(seq, *key):
    return seq[int(u(*key) * len(seq))]


# date_fmt, sign ("signed" | "drcr" | "parens"), thousands ("," or ""), decimal ("." or ","), sep
BANKS = {
    "coldharbour": dict(date_fmt="%d/%m/%Y", sign="signed", thousands=",", decimal=".", sep=";"),
    "pennant":     dict(date_fmt="%d.%m.%y", sign="drcr",   thousands="",  decimal=".", sep=";"),
    "fenwick":     dict(date_fmt="%Y-%m-%d", sign="signed", thousands="",  decimal=".", sep=","),
    "ardent":      dict(date_fmt="%Y-%m-%d", sign="drcr",   thousands="",  decimal=".", sep=","),
    "lyle":        dict(date_fmt="%d/%m/%Y", sign="parens", thousands=",", decimal=".", sep="|"),
    "quayside":    dict(date_fmt="%d/%m/%Y", sign="signed", thousands="",  decimal=".", sep="|"),
    "harbour":     dict(date_fmt="%d-%m-%Y", sign="drcr",   thousands=",", decimal=".", sep=";"),
    "brennan":     dict(date_fmt="%d.%m.%Y", sign="signed", thousands=".", decimal=",", sep=";"),
    "tamar":       dict(date_fmt="%m/%d/%Y", sign="signed", thousands=",", decimal=".", sep="\t"),
    "wolds":       dict(date_fmt="%d/%m/%y", sign="parens", thousands="",  decimal=".", sep=","),
    "solent":      dict(date_fmt="%Y%m%d",   sign="drcr",   thousands="",  decimal=".", sep="\t"),
    "dunmore":     dict(date_fmt="%d/%m/%Y", sign="signed", thousands=",", decimal=".", sep=";"),
}
CUSTOMERS_PER_BANK = {"coldharbour": 3, "pennant": 4, "fenwick": 3, "ardent": 3, "lyle": 3, "quayside": 4,
                      "harbour": 3, "brennan": 3, "tamar": 3, "wolds": 3, "solent": 4, "dunmore": 4}
MONTHS = [(2027 + (m // 12), m % 12 + 1) for m in range(25)]          # Jan 2027 .. Jan 2029


def month_days(y, m):
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return (nxt - date(y, m, 1)).days


def statements():
    """Every statement in the world, oldest first: 896 of them."""
    out = []
    for bank, ncust in CUSTOMERS_PER_BANK.items():
        out.extend(statements_for(bank, ncust, MONTHS))
    return out


def statements_for(bank, ncust, months):
    out = []
    for c in range(ncust):
        cust = f"{bank[:3].upper()}{c}"
        bal = Decimal(int(u("open", bank, c) * 900000)) / 100
        for (y, m) in months:
            if u("active", bank, c, y, m) < 0.10:      # not every customer files every month
                continue
            n = 8 + int(u("n", bank, c, y, m) * 30)
            lines = []
            for i in range(n):
                d = date(y, m, 1 + int(u("d", bank, c, y, m, i) * month_days(y, m)))
                big = u("big", bank, c, y, m, i) < 0.05
                amt = Decimal(int(u("a", bank, c, y, m, i) * (900000 if big else 60000)) + 1) / 100
                if big:
                    amt += 1000
                if u("neg", bank, c, y, m, i) < 0.35:
                    amt = -amt
                lines.append((d, amt, f"REF{bank[:2].upper()}{y % 100}{m:02d}{i:03d}"))
            lines.sort(key=lambda t: (t[0], t[2]))
            close = bal + sum(a for _, a, _ in lines)
            out.append(dict(id=f"{cust}-{y}{m:02d}", bank=bank, customer=cust, period=(y, m),
                            opening=bal, closing=close, lines=lines,
                            page_break=u("pb", bank, c, y, m) < 0.12))
            bal = close
    return out


def fmt_amount(a, spec):
    """Absolute amount in the bank's style: thousands separator (maybe none) and decimal mark."""
    intpart, frac = f"{abs(a):.2f}".split(".")
    groups = []
    while len(intpart) > 3:
        groups.insert(0, intpart[-3:]); intpart = intpart[:-3]
    groups.insert(0, intpart)
    return spec["thousands"].join(groups) + spec["decimal"] + frac


def render(st):
    """Raw statement text in the bank's own format."""
    spec = BANKS[st["bank"]]
    s = spec["sep"]
    rows = [f"OPEN{s}{fmt_amount(st['opening'], spec)}{s}{'-' if st['opening'] < 0 else ''}",
            f"DATE{s}REF{s}AMOUNT{s}DRCR"]
    for i, (d, a, ref) in enumerate(st["lines"]):
        if st["page_break"] and i == len(st["lines"]) // 2:
            rows.append("")                         # page break: a blank line mid-statement
        amt = fmt_amount(a, spec)
        if spec["sign"] == "signed":
            amt, flag = ("-" + amt if a < 0 else amt), ""
        elif spec["sign"] == "parens":
            amt, flag = (f"({amt})" if a < 0 else amt), ""
        else:
            flag = "DR" if a < 0 else "CR"
        rows.append(f"{d.strftime(spec['date_fmt'])}{s}{ref}{s}{amt}{s}{flag}")
    rows.append(f"CLOSE{s}{fmt_amount(st['closing'], spec)}{s}{'-' if st['closing'] < 0 else ''}")
    rows.append(f"COUNT{s}{len(st['lines'])}")
    return "\n".join(rows)


class ParseError(Exception):
    pass


def parse_amount(text, spec):
    t = text.strip()
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1]
    if t.startswith("-"):
        neg, t = True, t[1:]
    if spec["thousands"]:
        t = t.replace(spec["thousands"], "")
    if spec["decimal"] == ",":
        t = t.replace(",", ".")
    try:
        v = Decimal(t)
    except InvalidOperation:
        raise ParseError(f"amount {text!r}")
    return -v if neg else v


def parse_date(text, spec):
    from datetime import datetime
    try:
        return datetime.strptime(text.strip(), spec["date_fmt"]).date()
    except ValueError:
        raise ParseError(f"date {text!r}")


def parse(raw, spec, hooks=None):
    """Reference importer. `hooks` lets a mutant replace one step (used by the mutation lab)."""
    h = hooks or {}
    s = spec["sep"]
    rows = raw.split("\n")
    head = rows[0].split(s)
    opening = h.get("amount", parse_amount)(head[1], spec) * (-1 if head[2] == "-" else 1)
    lines, closing, count = [], None, None
    body = rows[2:]
    for r in body:
        if r == "":
            if h.get("stop_at_blank"):
                break
            continue
        f = r.split(s)
        if f[0] == "CLOSE":
            closing = h.get("amount", parse_amount)(f[1], spec) * (-1 if f[2] == "-" else 1); continue
        if f[0] == "COUNT":
            count = int(f[1]); continue
        try:
            d = h.get("date", parse_date)(f[0], spec)
        except ParseError:
            if h.get("skip_bad_dates"):
                continue
            raise
        a = h.get("amount", parse_amount)(f[2], spec)
        if spec["sign"] == "drcr":
            a = h.get("drcr", lambda a, flag: -a if flag == "DR" else a)(a, f[3])
        lines.append((d, a, h.get("ref", lambda x: x)(f[1])))
    if h.get("drop_last") and lines:
        lines = lines[:-1]
    if h.get("skip_first") and lines:
        lines = lines[1:]
    return dict(opening=opening, closing=closing, count=count, lines=lines)


def reconcile(st, parsed):
    """Kestrel's reconciliation check. Returns a list of findings; empty means the statement reconciles."""
    out = []
    if parsed["opening"] + sum(a for _, a, _ in parsed["lines"]) != parsed["closing"]:
        out.append("balance")
    if parsed["count"] is not None and parsed["count"] != len(parsed["lines"]):
        out.append("count")
    y, m = st["period"]
    if any((d.year, d.month) != (y, m) for d, _, _ in parsed["lines"]):
        out.append("period")
    return out


def check(st, spec, hooks=None):
    try:
        return reconcile(st, parse(render(st), spec, hooks))
    except ParseError as e:
        return [f"parse:{e}"]


def features(st):
    """Input features a defect might need in order to show: used to pick statements that exercise them."""
    spec = BANKS[st["bank"]]
    f = set()
    if any(abs(a) >= 1000 for _, a, _ in st["lines"]):
        f.add("thousands")
    if spec["sign"] == "parens" and any(a < 0 for _, a, _ in st["lines"]):
        f.add("parens")
    if any(d.month == 2 and d.day == 29 for d, _, _ in st["lines"]):
        f.add("leap_day")
    if st["page_break"]:
        f.add("page_break")
    if any(d.day > 12 for d, _, _ in st["lines"]):
        f.add("day_gt_12")
    return f
