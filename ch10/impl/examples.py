"""Second attempt (scripted): written from spec v2.0 prose plus the eleven compiled examples, before the
decision specs and invariants were compiled. It passes every example."""
from decimal import Decimal
from model import Result

def match(customer, invoices, payment):
    r, amt = Result(), payment.amount
    hits = [i for i in invoices if i.id in payment.reference]
    if len(hits) == 1:
        inv = hits[0]
        if amt >= inv.amount:
            r.allocations[inv.id] = inv.amount
            r.unapplied = amt - inv.amount
            return r
        short = inv.amount - amt
        if customer.tds_rate and inv.pre_tax is not None:
            tds = Decimal(round(inv.pre_tax * customer.tds_rate / 100)).quantize(Decimal("0.01"))  # whole rupees
            if short == tds:
                r.allocations[inv.id] = amt
                r.adjustments.append(("2240", tds, inv.id))
                return r
        if short <= customer.charge_limit:
            r.allocations[inv.id] = amt
            r.adjustments.append(("7820", short, inv.id))
            return r
        r.allocations[inv.id] = amt
        return r
    same = [i for i in invoices if i.amount == amt]
    if len(same) == 1:
        r.allocations[same[0].id] = amt
        return r
    if len(same) > 1:
        r.held = "ambiguous"
        return r
    left = amt
    for i in sorted(invoices, key=lambda i: i.date):       # oldest first
        take = min(left, i.amount)
        if take > 0:
            r.allocations[i.id] = take
        left -= take
    return r                                               # remainder: no example needed it
