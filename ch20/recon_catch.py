"""Listing 20.3: measure the scoped reconciliation attestation by mutation.

Each mutant is one plausible importer defect for one bank (the shapes Kestrel has seen: swapped day and month,
DR/CR inverted, thousands separators, parentheses negatives, a leap day dropped, a page break that ends the parse,
a reference truncated). A mutant is KILLED by a check if at least one statement it touches fails reconciliation.
  scoped  = the attestation as built in Chapter 19: the latest six statements of each affected customer
  full    = every statement of the affected bank (the 06:00 suite)
  guided  = scoped plus, per bank, the latest statement exhibiting each input feature a defect might need
usage: python3 recon_catch.py"""
from datetime import datetime
from world import BANKS, ParseError, check, features, statements
from evalkit import wilson


def strict_date(text, spec):
    try:
        return datetime.strptime(text.strip(), spec["date_fmt"]).date()
    except ValueError:
        raise ParseError(text)


def swapped(fmt):
    return fmt.replace("%d", "\x00").replace("%m", "%d").replace("\x00", "%m")


def mutants():
    """(operator, bank, hooks) for every operator that applies to the bank's format."""
    from world import parse_amount
    out = []
    for bank, spec in BANKS.items():
        f = spec["date_fmt"]
        if "%d" in f and "%m" in f:
            def swap_fallback(t, s, f=f):                     # KES-1312's shape: try the other order first
                for g in (swapped(f), f):
                    try:
                        return datetime.strptime(t.strip(), g).date()
                    except ValueError:
                        pass
                raise ParseError(t)
            out.append(("swap_dm_fallback", bank, {"date": swap_fallback}))
        if "%y" in f:
            out.append(("two_digit_century", bank,
                        {"date": lambda t, s: strict_date(t, s).replace(year=strict_date(t, s).year - 100)}))
        if spec["sign"] == "drcr":
            out.append(("drcr_inverted", bank, {"drcr": lambda a, flag: a if flag == "DR" else -a}))
            out.append(("drcr_ignored", bank, {"drcr": lambda a, flag: a}))
        if spec["thousands"]:
            def first_group(t, s):                            # stops at the thousands separator: 1,234.56 -> 1
                head = t.strip().split(s["thousands"])[0]
                if s["thousands"] in t:
                    return parse_amount(head + s["decimal"] + "00", s)
                return parse_amount(t, s)
            out.append(("thousands_truncated", bank, {"amount": first_group}))
        if spec["sign"] == "parens":
            out.append(("parens_positive", bank, {"amount": lambda t, s: parse_amount(t.strip("()"), s)}))
        def no_leap(t, s):                                    # a hand-rolled date check that thinks Feb has 28 days
            d = strict_date(t, s)
            if d.month == 2 and d.day == 29:
                raise ParseError(t)
            return d
        out.append(("leap_day_skipped", bank, {"date": no_leap, "skip_bad_dates": True}))
        out.append(("stop_at_blank", bank, {"stop_at_blank": True}))
        out.append(("drop_last_line", bank, {"drop_last": True}))
        out.append(("ref_truncated", bank, {"ref": lambda r: r[:10]}))
    return out


def scope_sets(allst):
    by_cust = {}
    for st in allst:
        by_cust.setdefault(st["customer"], []).append(st)
    scoped = {}
    for cust, sts in by_cust.items():
        scoped.setdefault(sts[0]["bank"], []).extend(sts[-6:])      # latest six per affected customer
    guided = {b: list(v) for b, v in scoped.items()}
    for bank in BANKS:                       # add the latest statement showing each feature the scope lacks
        have = set().union(*(features(s) for s in guided[bank]))
        bank_sts = [s for s in allst if s["bank"] == bank]
        for feat in sorted(set().union(*(features(s) for s in bank_sts)) - have):
            guided[bank].append([s for s in bank_sts if feat in features(s)][-1])
    full = {}
    for st in allst:
        full.setdefault(st["bank"], []).append(st)
    return {"scoped": scoped, "full": full, "guided": guided}


def exercised(bank, hooks, sts):
    """Does the mutant change the parse of any statement at all? If not, no reconciliation could see it."""
    from world import parse, render
    spec = BANKS[bank]
    for st in sts:
        try:
            if parse(render(st), spec, hooks) != parse(render(st), spec):
                return True
        except ParseError:
            return True
    return False


def killed(bank, hooks, sts):
    spec = BANKS[bank]
    return any(check(st, spec, hooks) for st in sts)


if __name__ == "__main__":
    allst = statements()
    sets = scope_sets(allst)
    ms = mutants()
    sizes = {k: sum(len(v) for v in s.values()) for k, s in sets.items()}
    print(f"{len(allst)} statements, 12 banks; {len(ms)} mutants (operator x bank, where the operator applies)")
    print(f"statements per run: scoped {sizes['scoped']}, guided {sizes['guided']}, full {sizes['full']}\n")
    ops = sorted({m[0] for m in ms}, key=lambda o: [m[0] for m in ms].index(o))
    tot = {k: 0 for k in sets}
    survivors = []
    print(f"{'operator':20} {'mutants':>7} {'scoped':>7} {'guided':>7} {'full':>5}")
    for op in ops:
        row = [m for m in ms if m[0] == op]
        k = {name: sum(killed(b, h, s[b]) for _, b, h in row) for name, s in sets.items()}
        for name in sets:
            tot[name] += k[name]
        for _, b, h in row:
            if not killed(b, h, sets["scoped"][b]):
                survivors.append((op, b, killed(b, h, sets["full"][b]), exercised(b, h, sets["full"][b])))
        print(f"{op:20} {len(row):>7} {k['scoped']:>7} {k['guided']:>7} {k['full']:>5}")
    n = len(ms)
    print()
    for name in ("scoped", "guided", "full"):
        lo, hi = wilson(tot[name], n)
        print(f"{name:7} killed {tot[name]:>3}/{n} = {100 * tot[name] / n:5.1f}%  (95% Wilson {100 * lo:.1f}-{100 * hi:.1f}%)")
    visible = n - sum(1 for _, _, fk, ex in survivors if not fk)
    print(f"\nof the {visible} mutants the full suite can see: scoped {tot['scoped']} "
          f"({100 * tot['scoped'] / visible:.1f}%), guided {tot['guided']} ({100 * tot['guided'] / visible:.1f}%)")
    print("\nsurvivors of the scoped attestation:")
    why = {}
    for op, b, full_kills, ex in survivors:
        r = ("trigger absent from scope" if full_kills else
             "changes the parse, reconciles anyway" if ex else "no statement in the suite exercises it")
        why.setdefault((op, r), []).append(b)
    for (op, r), banks in why.items():
        print(f"  {op:18} x{len(banks):<2} {r}: {', '.join(banks)}")
