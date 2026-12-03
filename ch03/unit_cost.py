"""Unit economics of one merged change, and which lever moves it. Stdlib only.

All rates are illustrative inputs, not measurements; change them to your own.
Run:  python3 unit_cost.py
"""
ENG_PER_MIN = 1.20        # loaded engineer cost, currency units per minute
INCIDENT = 2400.0         # average cost of an escaped defect that reaches customers

MODES = {
    # author_min: human minutes writing or prompting; tokens_m: million tokens per change
    # price: per million tokens; review_min: human review minutes per round
    # rounds: review rounds per change; escape: share of merged changes with a defect
    "hand-written":            dict(author_min=180, tokens_m=0.0, price=0.0, review_min=25, rounds=1.3, escape=0.020),
    "agent, no harness":       dict(author_min=25,  tokens_m=1.6, price=6.0, review_min=45, rounds=2.0, escape=0.045),
    "agent, harnessed":        dict(author_min=30,  tokens_m=2.2, price=6.0, review_min=20, rounds=1.2, escape=0.012),
}

def cost(m):
    parts = {
        "author": m["author_min"] * ENG_PER_MIN,
        "tokens": m["tokens_m"] * m["price"],
        "review": m["review_min"] * m["rounds"] * ENG_PER_MIN,
        "escapes": m["escape"] * INCIDENT,
    }
    return parts, sum(parts.values())

def show(title, modes):
    print(title)
    print(f"  {'mode':<20}{'author':>8}{'tokens':>8}{'review':>8}{'escapes':>9}{'total':>8}")
    for name, m in modes.items():
        p, total = cost(m)
        print(f"  {name:<20}{p['author']:>8.0f}{p['tokens']:>8.1f}{p['review']:>8.0f}"
              f"{p['escapes']:>9.0f}{total:>8.0f}")

if __name__ == "__main__":
    show("Cost per merged change (illustrative currency units)", MODES)
    base = MODES["agent, harnessed"]; _, b = cost(base)
    print("\nOne lever at a time, applied to 'agent, harnessed' (total %.0f):" % b)
    levers = {
        "token price halves":        dict(price=base["price"] / 2),
        "tokens per change halve":   dict(tokens_m=base["tokens_m"] / 2),
        "review minutes halve":      dict(review_min=base["review_min"] / 2),
        "review rounds 1.2 -> 1.0":  dict(rounds=1.0),
        "escape rate halves":        dict(escape=base["escape"] / 2),
    }
    for name, change in levers.items():
        _, t = cost({**base, **change})
        print(f"  {name:<26} {t:>6.0f}  ({(t - b) / b:+.1%})")
