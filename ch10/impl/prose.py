"""First attempt (scripted to stand for what came back): written from the prose rules of spec v1.0 only,
before examples, decisions or invariants existed. Every line here is a plausible reading of the prose."""
from decimal import Decimal
from model import Result

def match(customer, invoices, payment):
    r, amt = Result(), payment.amount
    hits = [i for i in invoices if i.id in payment.reference]
    if len(hits) == 1:
        inv = hits[0]
        if amt >= inv.amount:
            r.allocations[inv.id] = amt                    # "settles that invoice": the whole payment goes to it
            return r
        short = inv.amount - amt
        if short <= customer.charge_limit:                 # v1.0 precedence: charges before TDS
            r.allocations[inv.id] = amt
            r.adjustments.append(("7820", short, inv.id))
            return r
        if customer.tds_rate:
            tds = Decimal(str(round(float(inv.amount) * float(customer.tds_rate) / 100, 2)))  # "outstanding less TDS"
            if short == tds:
                r.allocations[inv.id] = amt
                r.adjustments.append(("2240", tds, inv.id))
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
    for i in sorted(invoices, key=lambda i: i.date):
        if left <= 0:
            break
        take = min(left, i.amount)
        r.allocations[i.id] = take
        left -= take
    r.unapplied = left
    return r
