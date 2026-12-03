"""Mutation testing of the recovered spec (Ford's idea applied to a model, not to code): change one rule at a time
and replay the held-out year. A mutant the evidence cannot tell apart from the spec marks a rule the archive does
not constrain."""
import copy
import corpus, replay, spec_engine

MUTANTS = [
    ("window 7 -> 6 business days",      lambda s: s["amount_only"].update(window_business_days=6)),
    ("window 7 -> 8 business days",      lambda s: s["amount_only"].update(window_business_days=8)),
    ("calendar 2019 list -> full list",  lambda s: s["amount_only"].update(calendar="full")),
    ("reference limit 18 -> none",       lambda s: s["reference"].update(field_limit=None)),
    ("reference limit 18 -> 20",         lambda s: s["reference"].update(field_limit=20)),
    ("reference tolerance 1p -> 0p",     lambda s: s["reference"].update(tolerance_p=0)),
    ("reference tolerance 1p -> 2p",     lambda s: s["reference"].update(tolerance_p=2)),
    ("amount tolerance 1p -> 2p",        lambda s: s["amount_only"].update(tolerance_p=2)),
    ("no payer-day group",               lambda s: s["payer_day_group"].update(enabled=False)),
    ("no habits table",                  lambda s: s["identify"].update(habits=False)),
    ("year-end hold 3 days -> 0",        lambda s: s.update(year_end_hold_days=0)),
    ("year-end hold 3 days -> 4",        lambda s: s.update(year_end_hold_days=4)),
]

def held_out(cases, gold):
    keep = [(c, g) for c, g in zip(cases, gold) if c["statement"]["date"] >= "2029-03-01"]
    return [c for c, _ in keep], [g for _, g in keep]

if __name__ == "__main__":
    cases, gold = corpus.build(), None
    gold = replay.load_gold(cases)
    hc, hg = held_out(cases, gold)
    base = spec_engine.load()
    print(f"held-out year: {len(hc)} statements, {sum(len(g['decisions']) for g in hg)} lines")
    survivors = 0
    for name, mutate in MUTANTS:
        s = copy.deepcopy(base); mutate(s)
        rows = replay.replay(hc, hg, lambda c: spec_engine.match_statement(c, s))
        diff = sum(1 for r in rows if not r[1])
        survivors += diff == 0
        print(f"  {name:34s} {diff:4d} lines differ  {'killed' if diff else 'SURVIVED: the archive does not pin this rule'}")
    print(f"{len(MUTANTS) - survivors} of {len(MUTANTS)} mutants killed by the held-out year")
