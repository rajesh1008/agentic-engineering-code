"""Listing 21.1: check a 'no behaviour change' consolidation by comparing what was deleted with what replaced it.

    python3 consolidation_check.py [base] [head]     (defaults: main pr-2291)

1. The suite at both commits (it was green at both).
2. From the diff: every deleted function, and the function its call sites now use instead.
3. Differential test: deleted function at base vs replacement at head, on every combination of statuses.
4. The callers, replayed on a synthetic Monday: proposal lines and ageing rows that change.
"""
import re, sys
import lab


def replacements(diff):
    """Map deleted functions to the callee that took their place at the same call sites."""
    removed_defs, removed, added = {}, [], []
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("-") and not line.startswith("---"):
            m = re.match(r"-def (\w+)\(", line)
            if m:
                removed_defs[m.group(1)] = current
            removed.append((current, line[1:]))
        elif line.startswith("+") and not line.startswith("+++"):
            added.append((current, line[1:]))
    found = {}
    for name, path in removed_defs.items():
        for f, old in removed:
            if f != path or f"{name}(" not in old or old.lstrip().startswith("def "):
                continue
            for g, new in added:   # same call, different callee: "_open_balance(" -> "outstanding_amount("
                m = re.fullmatch(re.escape(old).replace(re.escape(name + "("), r"(\w+)\("), new)
                if g == f and m:
                    found[name] = (path, m.group(1))
    return found


def module_of(path):
    return path[:-3].replace("/", ".")


def main(base="main", head="pr-2291"):
    lab.ensure_repo()
    old_tree, new_tree = lab.tree(base), lab.tree(head)
    print(f"{head} against {base}: {lab.git('log', '-1', '--format=%s', head).strip()}")
    print(lab.git("diff", "--stat", base, head).rstrip())
    for ref, path in ((base, old_tree), (head, new_tree)):
        ok, summary = lab.run_suite(path)
        print(f"suite at {ref:8}: {summary}")
    diff = lab.git("diff", "-U0", base, head)
    reps = replacements(diff)
    print("\ndeleted helpers and what replaced them at their call sites:")
    cases = lab.balance_cases()
    imports = dict(re.findall(r"^\+from \.(\w+) import (\w+)", diff, re.M)[::-1])
    for name, (path, new) in sorted(reps.items()):
        home = next((f"payables/{m}.py" for m, fn in imports.items() if fn == new), path)
        old_vals = lab.probe(old_tree, f"{module_of(path)}:{name}", cases)     # subprocess in a worktree
        new_vals = lab.probe(new_tree, f"{module_of(home)}:{new}", cases)
        diffs = [(c, o, n) for c, o, n in zip(cases, old_vals, new_vals) if o != n]
        verdict = "same on all" if not diffs else f"DIFFERS on {len(diffs)} of"
        print(f"  {path}::{name} -> {home}::{new}  {verdict} {len(cases)} cases")
        if diffs:
            common = set.intersection(*({p[2] for p in c["payments"]} for c, _, _ in diffs))
            statuses = sorted(common)
            c, o, n = min(diffs, key=lambda d: len(d[0]["payments"]))
            print(f"    every differing case has a payment with status {', '.join(repr(s) for s in statuses)}")
            print(f"    smallest: invoice 10,000p, payments {[(p[1], p[2]) for p in c['payments']]}: "
                  f"old {o:,}p, new {n:,}p")
    worlds = lab.monday_world()
    old_out, new_out = lab.callers(old_tree, worlds), lab.callers(new_tree, worlds)
    print(f"\nreplaying the callers on a synthetic Monday 14 May 2029 06:00 ({len(worlds)} payables customers):")
    extra_total, rows_changed, hit = 0, 0, []
    for cust in worlds:
        o = {tuple(l) for l in old_out[cust]["proposal"]}
        n = {tuple(l) for l in new_out[cust]["proposal"]}
        extra = sorted(n - o, key=lambda l: l[1])
        if old_out[cust]["ageing"] != new_out[cust]["ageing"]:
            rows_changed += 1
        if extra:
            amount = sum(l[2] for l in extra)
            extra_total += amount
            by_supplier = {}
            for s, _, a in extra:
                by_supplier[s] = by_supplier.get(s, 0) + a
            top = max(by_supplier.items(), key=lambda kv: kv[1])
            hit.append((cust, len(extra), amount, len(by_supplier), top))
    for cust, k, amount, nsup, top in hit:
        print(f"  {cust}: {k:2} invoices already with the bank are proposed again, GBP {amount / 100:>10,.2f} "
              f"to {nsup} suppliers (largest: {top[0]}, GBP {top[1] / 100:,.2f})")
    print(f"  total: {sum(h[1] for h in hit)} invoices at {len(hit)} customers, GBP {extra_total / 100:,.2f} proposed twice")
    print(f"  ageing reports changed for {rows_changed} customers")


if __name__ == "__main__":
    main(*sys.argv[1:3])
