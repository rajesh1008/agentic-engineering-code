"""Listing 25.5: characterisation tests recorded, not written (Ford: retrofitting tests by revision).

Records the output of an export on the release being left (golden files), replays the same inputs on the
next release, and reports each difference by field. The export, its data and the two releases' aggregate
behaviour are a stand-in: from Django 5.0, StringAgg returns None for no rows instead of '' (deprecation
timeline). usage: python3 characterize.py
"""
import csv, io, json, random

def string_agg(values, release):
    """What the ORM hands back for StringAgg(..., delimiter='; ') on each release."""
    if values: return "; ".join(values)
    return "" if release == "4.2" else None

def export(statements, release, explicit_default=False):
    """The customer CSV: one row per statement line, notes aggregated from its matched invoices."""
    out = io.StringIO(); w = csv.writer(out)
    w.writerow(["line_id", "amount", "notes"])
    for st in statements:
        for line in st["lines"]:
            notes = string_agg(line["notes"], release)
            if explicit_default and notes is None: notes = ""      # StringAgg(..., default=Value(""))
            w.writerow([line["id"], f"{line['amount']:.2f}", f"{notes}"])    # every field formatted, as the old code did
    return out.getvalue()

def corpus(n=40, seed=2504):
    rng = random.Random(seed); sts = []
    for s in range(n):
        lines = [{"id": f"S{s:03d}-{k}", "amount": rng.randint(100, 900000) / 100,
                  "notes": [f"INV-{rng.randint(1000, 9999)}" for _ in range(rng.choice([0, 0, 1, 1, 1, 2]))]}
                 for k in range(rng.randint(3, 12))]
        sts.append({"id": s, "lines": lines})
    return sts

def record(statements, release):
    return {st["id"]: export([st], release) for st in statements}

def compare(golden, statements, release, **kw):
    diffs = []
    for st in statements:
        old = list(csv.reader(io.StringIO(golden[st["id"]])))
        new = list(csv.reader(io.StringIO(export([st], release, **kw))))
        for a, b in zip(old[1:], new[1:]):
            for col, x, y in zip(old[0], a, b):
                if x != y: diffs.append((st["id"], a[0], col, x, y))
    return diffs

if __name__ == "__main__":
    sts = corpus()
    golden = record(sts, "4.2")
    lines = sum(len(s["lines"]) for s in sts)
    print(f"recorded {len(golden)} golden exports on 4.2 ({lines} lines)")
    d = compare(golden, sts, "5.0")
    by_col = sorted({c for _, _, c, _, _ in d})
    print(f"replayed on 5.0: {len(d)} differences in {len({x[0] for x in d})} of {len(sts)} statements, columns {by_col}")
    for st, line, col, x, y in d[:3]:
        print(f"    statement {st:>3} line {line}: {col} {x!r} -> {y!r}")
    d2 = compare(golden, sts, "5.0", explicit_default=True)
    print(f"replayed on 5.0 with an explicit default: {len(d2)} differences")
