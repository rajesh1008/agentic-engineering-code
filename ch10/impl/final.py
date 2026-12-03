"""Matching rules v2, third attempt: written against the rules, examples, decisions and invariants.
Each rule carries a `# spec:` tag that drift_check.py reads."""
from decimal import Decimal, ROUND_HALF_UP
from model import Result

CENT, RUPEE = Decimal("0.01"), Decimal("1")         # spec: D-01

def tds_amount(inv, rate):                      # spec: D-03
    return (inv.pre_tax * rate / 100).quantize(RUPEE, rounding=ROUND_HALF_UP).quantize(CENT)

def named_invoice(invoices, reference):          # spec: D-06
    hits = [i for i in invoices if i.id in reference]
    return hits[0] if len(hits) == 1 else None

def oldest_first(invoices):                      # spec: D-04
    return sorted(invoices, key=lambda i: (i.date, i.id))

def match(customer, invoices, payment):
    r, amt = Result(), payment.amount
    inv = named_invoice(invoices, payment.reference)
    if inv is not None:
        if amt >= inv.amount:                                       # spec: MR-01, MR-06
            r.allocations[inv.id] = inv.amount
            r.unapplied = amt - inv.amount
            return r
        short = inv.amount - amt
        if customer.tds_rate and inv.pre_tax is not None:          # spec: MR-03, D-05
            tds = tds_amount(inv, customer.tds_rate)
            if short == tds:
                r.allocations[inv.id] = amt
                r.adjustments.append(("2240", tds, inv.id))
                return r
        if short <= customer.charge_limit:                          # spec: MR-02, D-02
            r.allocations[inv.id] = amt
            r.adjustments.append(("7820", short, inv.id))
            return r
        r.allocations[inv.id] = amt                                 # part payment on the named invoice
        return r
    same = [i for i in invoices if i.amount == amt]
    if len(same) == 1:                                              # spec: MR-04
        r.allocations[same[0].id] = amt
        return r
    if len(same) > 1:
        r.held = "ambiguous"
        return r
    left = amt
    for i in oldest_first(invoices):                                # spec: MR-05
        if left <= 0:
            break
        take = min(left, i.amount)
        r.allocations[i.id] = take
        left -= take
    r.unapplied = left                                              # spec: MR-06
    return r
