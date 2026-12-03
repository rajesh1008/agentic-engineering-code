"""Concrete finite refinement checks for the existing Chapter 10 matcher."""
from decimal import Decimal
from itertools import product
from pathlib import Path
import sys

CHAPTER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CHAPTER))
from model import Customer, Invoice, Payment
from impl import final, examples


def oracle(gross, paid, pretax, rate, limit):
    """Decision table over positive integer minor units, one named invoice.
    Output = (cash allocation, unapplied cash, bank charge, TDS).
    """
    short = gross - paid
    tds = 0 if rate is None else 100 * ((pretax * rate + 5000) // 10000)
    if short <= 0:
        return gross, -short, 0, 0
    if rate is not None and short == tds:
        return paid, 0, 0, short
    if short <= limit:
        return paid, 0, short, 0
    return paid, 0, 0, 0


def money(cents):
    return Decimal(cents) / 100


def concrete(gross, paid, pretax, rate, limit, implementation=final):
    c = Customer('C1','INR' if rate is not None else 'GBP',money(limit),
                 Decimal(rate) if rate is not None else None)
    invoice = Invoice('INV-00001', money(gross), '2027-01-01', money(pretax))
    result = implementation.match(c,[invoice],Payment(money(paid),'INV-00001'))
    if result.held or set(result.allocations) != {invoice.id}:
        raise AssertionError('unexpected hold or allocation identity')
    if any(a not in {'7820','2240'} or i != invoice.id or v <= 0
           for a,v,i in result.adjustments):
        raise AssertionError('unexpected adjustment')
    if len(result.adjustments) > 1:
        raise AssertionError('unexpected multiple adjustments')
    def minor(d):
        if d != d.quantize(Decimal('0.01')):
            raise AssertionError('fractional minor unit')
        return int(d*100)
    return (minor(result.allocations[invoice.id]), minor(result.unapplied),
            sum(minor(v) for a,v,i in result.adjustments if a=='7820'),
            sum(minor(v) for a,v,i in result.adjustments if a=='2240'))


def cases():
    # Around whole-rupee half-up boundaries, small values and larger examples.
    for gross, rate, limit in product((1,99,100,499,500,501,2499,2500,2501,10000),
                                      (None,2,10),(0,1,99,100,500)):
        for pretax in sorted({0,gross//2,gross}):
            tds = 0 if rate is None else 100*((pretax*rate+5000)//10000)
            candidates = {1,gross,gross+1,gross-1,gross-limit-1,gross-limit,gross-limit+1,
                          gross-tds-1,gross-tds,gross-tds+1}
            for paid in sorted(p for p in candidates if p>0):
                yield gross,paid,pretax,rate,limit


def report():
    n=0; mismatches=[]; earlier_mismatches=[]; branches={'exact_or_over':0,'tds':0,'charge':0,'partial':0}
    for case in cases():
        expected = oracle(*case)
        observed = concrete(*case)
        n+=1
        if expected != observed:
            mismatches.append({'input':case,'expected':expected,'actual':observed})
        earlier = concrete(*case, implementation=examples)
        if earlier != expected:
            earlier_mismatches.append({'input':case,'expected':expected,'actual':earlier})
        branch = 'exact_or_over' if case[1]>=case[0] else 'tds' if expected[3] else 'charge' if expected[2] else 'partial'
        branches[branch]+=1
    return {'cases':n,'mismatches':mismatches,'branches':branches,'earlier_example_implementation_mismatch_count':len(earlier_mismatches),
            'first_earlier_mismatch':earlier_mismatches[0] if earlier_mismatches else None}
