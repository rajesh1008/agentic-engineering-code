"""Run the three kinds of spec against each implementation:
examples (compiled from the .feature file), decisions and invariants (as property checks on generated cases).
Usage: python3 run_checks.py [impl ...]   (default: prose examples final)"""
import importlib, io, json, os, random, sys, unittest
from decimal import Decimal as D, ROUND_HALF_UP
from model import Customer, Invoice, Payment

N, SEED = 2000, 10
C = D("0.01")

def run_examples(name):
    os.environ["IMPL"] = name
    for m in [k for k in sys.modules if k.startswith("generated")]:
        del sys.modules[m]
    suite = unittest.defaultTestLoader.loadTestsFromName("generated.test_spec")
    res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    failed = []
    for test, tb in res.failures + res.errors:
        msg = [l for l in tb.splitlines() if "AssertionError" in l or "Error" in l][-1]
        failed.append((test._testMethodName[5:].replace("_", "-"), msg.split(": ", 1)[-1][:70]))
    return res.testsRun, sorted(failed)

def gen_case(rng):
    tds = rng.random() < 0.4
    cust = Customer("C%04d" % rng.randint(1, 999), "INR" if tds else "GBP",
                    D("500.00") if tds else D("15.00"), D(rng.choice(["2", "10"])) if tds else None)
    invs = []
    for k in range(rng.randint(1, 4)):
        if tds:
            pre = D(rng.randint(100, 2_000_000)) / 100
            if rng.random() < 0.25:                               # pre_tax whose TDS ends in exactly half a rupee
                pre = (D(rng.randint(1, 5000)) + D("0.5")) * 100 / cust.tds_rate
            gross = (pre * D("1.18")).quantize(C)
        else:
            pre, gross = None, D(rng.randint(500, 900_000)) / 100
        invs.append(Invoice(f"INV-{40000 + k}", gross, f"2027-01-{rng.randint(1, 4):02d}", pre))
    target = rng.choice(invs)
    kind = rng.choice(["exact", "charge", "tds", "part", "over", "unref-part", "unref-over"])
    ref = f"Payment {target.id}"
    if kind == "exact":
        amt = target.amount
    elif kind == "charge":
        amt = target.amount - D(rng.randint(1, 1500)) / 100
    elif kind == "tds" and tds:
        amt = target.amount - (target.pre_tax * cust.tds_rate / 100).quantize(D("1"), rounding=ROUND_HALF_UP)
    elif kind in ("part", "tds"):
        amt = (target.amount * D(rng.randint(10, 90)) / 100).quantize(C)
    elif kind == "over":
        amt = target.amount + D(rng.randint(1, 50000)) / 100
    else:
        ref = "BACS PAYMENT"
        total = sum(i.amount for i in invs)
        amt = (total * D(rng.randint(10, 90)) / 100).quantize(C) if kind == "unref-part" else total + D(rng.randint(1, 9999)) / 100
    return cust, invs, Payment(max(amt, C), ref)

def violations(impl, cust, invs, pay, rng):
    r = impl.match(cust, invs, pay)
    out = []
    adj_by = {}
    for acct, a, inv in r.adjustments:
        adj_by[inv] = adj_by.get(inv, D(0)) + a
    if r.held is None and sum(r.allocations.values(), D(0)) + r.unapplied != pay.amount:
        out.append("I-1")
    if any(r.allocations.get(i.id, D(0)) + adj_by.get(i.id, D(0)) > i.amount for i in invs):
        out.append("I-2")
    if r.held and (r.allocations or r.adjustments or r.unapplied):
        out.append("I-3")
    byid = {i.id: i for i in invs}
    if any(acct not in ("7820", "2240") or r.allocations.get(inv, D(0)) + a != byid[inv].amount
           for acct, a, inv in r.adjustments):
        out.append("I-4")
    shuffled = invs[:]
    rng.shuffle(shuffled)
    if impl.match(cust, shuffled, pay).key() != r.key():
        out.append("I-5")
    named = [i for i in invs if i.id in pay.reference]
    if cust.tds_rate and len(named) == 1 and r.held is None:
        want = (named[0].pre_tax * cust.tds_rate / 100).quantize(D("1"), rounding=ROUND_HALF_UP)
        posted = [a for acct, a, inv in r.adjustments if acct == "2240"]
        if (named[0].amount - pay.amount == want) != (posted == [want]) or any(a != want for a in posted):
            out.append("I-6")
    return out

def run_properties(name):
    impl = importlib.import_module("impl." + name)
    rng = random.Random(SEED)
    counts, first = {}, {}
    for n in range(N):
        case = gen_case(rng)
        for v in violations(impl, *case, rng):
            counts[v] = counts.get(v, 0) + 1
            if v not in first or len(case[1]) < len(first[v][1][1]):
                first[v] = (n, case)                   # report the smallest case that breaks it
    return counts, first

def describe(case):
    cust, invs, pay = case
    inv = "; ".join(f"{i.id} {i.amount} {i.date}" + (f" pre_tax {i.pre_tax.quantize(C)}" if i.pre_tax else "") for i in invs)
    return f"{cust.currency}{' tds ' + str(cust.tds_rate) + '%' if cust.tds_rate else ''} | {inv} | pay {pay.amount} ref {pay.reference!r}"

def main(names):
    print(f"examples: generated/test_spec.py   properties: I-1..I-6 on {N} generated cases (seed {SEED})\n")
    print(f"{'implementation':<16}{'examples':>10}  " + "  ".join(f"I-{k}" for k in range(1, 7)))
    detail = []
    for name in names:
        ran, failed = run_examples(name)
        counts, first = run_properties(name)
        cells = "  ".join(f"{counts.get(f'I-{k}', 0):>3}" for k in range(1, 7))
        print(f"{name:<16}{ran - len(failed):>6}/{ran:<3}  {cells}")
        detail.append((name, failed, counts, first))
    json.dump({n: {"examples_failed": [x[0] for x in f], "examples_run": 10, "invariants": c} for n, f, c, _ in detail},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks_out.json"), "w"), indent=1)
    for name, failed, counts, first in detail:
        print(f"\n[{name}]")
        for sid, msg in failed:
            print(f"  example {sid} fails: {msg}")
        for v in sorted(first):
            n, case = first[v]
            print(f"  {v} first broken by case {n}: {describe(case)}")
        if not failed and not counts:
            print("  all examples pass; no invariant broken")

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main(sys.argv[1:] or ["prose", "examples", "final"])
