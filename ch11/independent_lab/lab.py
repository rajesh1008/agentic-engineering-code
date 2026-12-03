"""Independent acceptance and mutation experiment on the actual Chapter 10 matcher.
Only fixed, trusted source substitutions; never run arbitrary generated Python here.
"""
from dataclasses import dataclass
from decimal import Decimal as D
from itertools import product
from pathlib import Path
import importlib.util
import json
import random
import sys
import types
import unittest

CH10 = Path(__file__).resolve().parents[2] / 'ch10'
sys.path.insert(0, str(CH10))
from model import Customer, Invoice, Payment
from impl import final

@dataclass(frozen=True)
class Case:
    rows: tuple   # (id, minor units, date, pretax minor units or None)
    paid: int
    reference: str = 'ON ACCOUNT'
    limit: int = 0
    rate: int | None = None


def minor(x):
    if not isinstance(x, D) or not x.is_finite() or x != x.quantize(D('.01')):
        raise AssertionError('not finite Decimal minor units')
    return int(x * 100)


def money(x):
    return D(x) / 100


def inputs(case):
    return (Customer('C-TEST', 'INR' if case.rate else 'GBP', money(case.limit),
                     D(case.rate) if case.rate else None),
            [Invoice(i, money(n), date, money(pre) if pre is not None else None)
             for i,n,date,pre in case.rows],
            Payment(money(case.paid), case.reference))


def observed(case, impl=final):
    result = impl.match(*inputs(case))
    return (tuple(sorted((k, minor(v)) for k,v in result.allocations.items())),
            tuple(sorted((a, minor(v), k) for a,v,k in result.adjustments)),
            minor(result.unapplied), result.held)


def oracle(case):
    """Independent integer specification: prefix sums for FIFO, set selection for exact match.
    Restricted to unique non-overlapping IDs, positive cash, same customer and currency,
    and zero or one explicitly referenced open invoice. No parser or live posting guarantee.
    """
    rows = {i:(n,date,pre) for i,n,date,pre in case.rows}
    names = {i for i in rows if i in case.reference}
    if len(names) > 1:
        raise ValueError('multiple references require an owner decision')
    p = case.paid
    if names:
        i, = names
        n,_,pre = rows[i]
        cash = min(n,p)
        adjustment = ()
        short = n - cash
        tax = (100*((pre*case.rate+5000)//10000)
               if pre is not None and case.rate else 0)
        if short > 0:
            if short == tax:
                adjustment = (('2240',short,i),)
            elif short <= case.limit:
                adjustment = (('7820',short,i),)
        return (((i,cash),), adjustment, max(0,p-n), None)
    matches = {i for i,(n,_,_) in rows.items() if n == p}
    if len(matches) > 1:
        return ((),(),0,'ambiguous')
    if matches:
        i, = matches
        return (((i,p),),(),0,None)
    # Each invoice occupies a cash interval. Its allocation is the length
    # of the interval intersected with [0,p], not a copy of the production loop.
    ordered = sorted(rows, key=lambda i:(rows[i][1],i))
    allocations = []
    for j,i in enumerate(ordered):
        lower = sum(rows[k][0] for k in ordered[:j])
        upper = lower + rows[i][0]
        amount = max(0,min(upper,p)-lower)
        if amount:
            allocations.append((i,amount))
    return (tuple(sorted(allocations)),(),max(0,p-sum(n for n,_,_ in rows.values())),None)


def properties(case, result):
    alloc, adj, rem, held = result
    balances = {i:n for i,n,_,_ in case.rows}
    # I-1 and I-3 conflict for a held positive payment. Held cash remains
    # in suspense outside this Result; test zero effects, not fake conservation.
    if held:
        return held == 'ambiguous' and not alloc and not adj and rem == 0
    a = dict(alloc)
    if rem < 0 or sum(a.values())+rem != case.paid:
        return False
    if any(i not in balances or n <= 0 for i,n in alloc):
        return False
    if any(i not in balances or code not in ('7820','2240') or n <= 0
           for code,n,i in adj):
        return False
    for i,n in balances.items():
        delta = sum(v for _,v,k in adj if k == i)
        if a.get(i,0)+delta > n or (delta and a.get(i,0)+delta != n):
            return False
    return True


def finite_cases():
    """Two and three invoices, distinct and tied dates, exact/ambiguous/FIFO/reference."""
    for count in (2,3):
        for amounts in product((100,101,200), repeat=count):
            for dates in product(('2027-01-01','2027-01-02'),repeat=count):
                rows = tuple((f'INV-{100+j}',n,date,None)
                             for j,(n,date) in enumerate(zip(amounts,dates)))
                payments = sorted({1,*amounts, sum(amounts)-1,sum(amounts),sum(amounts)+1})
                for p in payments:
                    yield Case(rows,p)
                    yield Case(rows,p,'INV-100')
    # Independent single-reference rule boundaries absent from the original ten examples.
    for limit in (0,1,100,500):
        for short in (1,99,100,101,499,500,501):
            yield Case((('INV-100',1000,'2027-01-01',500),),1000-short,'INV-100',limit,10)
    yield Case((),101)
    yield Case((('INV-100',100,'2027-01-01',None),),99,'INV-100',1)


def seeded_cases(seed=1101, count=300):
    r = random.Random(seed)
    for _ in range(count):
        rows = tuple((f'INV-{100+j}',r.randint(1,100000),
                      f'2027-01-{r.randint(1,3):02}',None)
                     for j in range(r.randint(1,5)))
        p = r.choice([r.randint(1,200000),rows[0][1],sum(x[1] for x in rows)+1])
        yield Case(rows,p,r.choice(['ON ACCOUNT','INV-100']))


def metamorphic(case, impl=final):
    original = observed(case,impl)
    reversed_case = Case(tuple(reversed(case.rows)),case.paid,case.reference,case.limit,case.rate)
    # Reordering the input changes neither the selection nor the business result.
    return observed(reversed_case,impl) == original

# Single, reviewed source edits applied to the trusted, bundled final.py only.
MUTATIONS = {
    'strict_charge_limit': ('if short <= customer.charge_limit:', 'if short < customer.charge_limit:'),
    'wrong_tds_rounding': ('rounding=ROUND_HALF_UP','rounding="ROUND_HALF_EVEN"'),
    'gross_tax_basis': ('inv.pre_tax * rate','inv.amount * rate'),
    'wrong_charge_account': ('("7820", short, inv.id)','("9999", short, inv.id)'),
    'discard_overpayment': ('r.unapplied = amt - inv.amount','r.unapplied = CENT * 0'),
    'wrong_reference': ('i.id in reference','i.id == reference'),
    'pick_ambiguous': ('if len(same) == 1:', 'if len(same) >= 1:'),
    'reverse_fifo': ('key=lambda i: (i.date, i.id))','key=lambda i: (i.date, i.id), reverse=True)'),
    'missing_tie_break': ('key=lambda i: (i.date, i.id))','key=lambda i: i.date)'),
    'overallocate_fifo': ('take = min(left, i.amount)','take = left'),
    'drop_residual_cash': ('r.unapplied = left','r.unapplied = CENT * 0'),
    'partial_becomes_unapplied': ('r.allocations[inv.id] = amt                                 # part payment','r.unapplied = amt                                           # part payment'),
}


def mutant(name):
    src = Path(final.__file__).read_text()
    old,new = MUTATIONS[name]
    if src.count(old) != 1:
        raise ValueError('mutation site not uniquely identified: '+name)
    mod = types.ModuleType('fixed_teaching_mutant_'+name)
    exec(compile(src.replace(old,new,1),str(final.__file__),'exec'),mod.__dict__)
    return mod


def generated_suite(impl):
    """Run original ten public generated tests without altering their source."""
    spec = importlib.util.spec_from_file_location('public_spec_tests', CH10/'generated/test_spec.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.IMPL = impl
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(mod.SpecScenarios).run(result)
    return result.testsRun, len(result.failures), len(result.errors)


def independent_failure(impl, cases):
    for n,c in enumerate(cases):
        try:
            actual = observed(c,impl)
            if actual != oracle(c) or not properties(c,actual) or not metamorphic(c,impl):
                return {'case_index':n,'case':c.__dict__, 'reason':'oracle/property/permutation'}
        except Exception as exc:
            return {'case_index':n,'case':c.__dict__,'reason':type(exc).__name__}
    return None


def all_cases():
    # Additional reference prefix/suffix case forces exact-match mutant detection.
    return [*finite_cases(), *seeded_cases(), Case((('INV-100',100,'2027-01-01',None),('INV-101',200,'2027-01-02',None)),150,'invoice INV-100 payment')]


def report():
    cases = all_cases()
    baseline = generated_suite(final)
    if baseline[1:] != (0,0) or independent_failure(final,cases):
        raise AssertionError('unmutated baseline must be green before measuring mutation')
    rows = []
    for name in MUTATIONS:
        m = mutant(name)
        public = generated_suite(m)
        witness = independent_failure(m,cases)
        rows.append({'mutation':name,'public_failures':public[1], 'public_errors':public[2],
                     'independent_witness':witness})
    return {'public_examples':baseline[0],'independent_cases':len(cases),
            'seeded_cases':300,'baseline_mismatches':0,
            'public_killed':sum(x['public_failures']>0 for x in rows),
            'public_errors':sum(x['public_errors'] for x in rows),
            'independent_killed':sum(x['independent_witness'] is not None for x in rows),
            'mutants':rows}

if __name__=='__main__':
    print(json.dumps(report(),indent=2,sort_keys=True))
