"""A buy decision scored the way Ford's procurement matrix scores it, plus the two questions the matrix hides:
which scores rest on evidence, and how far a weight must move to change the answer (Listing 26.6).
Scores and weights are ILLUSTRATIVE (Kestrel's September 2030 review of the vendor assistant).
usage: python3 procure.py"""

CRITERIA = {  # weight, and whether each option's score came from Kestrel's own proof (True) or a demo/claim (False)
    "functionality (our disputes)": 0.30,
    "price":                         0.20,
    "extensibility":                 0.15,
    "user experience":               0.10,
    "exit cost (reversibility)":     0.10,
    "ecosystem":                     0.10,
    "track record":                  0.05,
}
OPTIONS = {   # criterion -> (score 1-5, measured?)
    "vendor assistant (buy)": {"functionality (our disputes)": (2, True), "price": (5, True), "extensibility": (2, False),
                               "user experience": (4, False), "exit cost (reversibility)": (3, False), "ecosystem": (4, False),
                               "track record": (2, False)},
    "desk (build, running)":  {"functionality (our disputes)": (5, True), "price": (3, True), "extensibility": (5, True),
                               "user experience": (3, True), "exit cost (reversibility)": (4, True), "ecosystem": (2, True),
                               "track record": (4, True)},
    "vendor model in desk":   {"functionality (our disputes)": (3, False), "price": (4, False), "extensibility": (4, False),
                               "user experience": (3, False), "exit cost (reversibility)": (4, False), "ecosystem": (3, False),
                               "track record": (2, False)},
}

def total(option, weights):
    return sum(weights[c] * OPTIONS[option][c][0] for c in weights)

def reweight(weights, crit, w):
    """Set one criterion's weight to w and scale the others so the weights still sum to 1."""
    rest = 1 - weights[crit]
    return {c: (w if c == crit else weights[c] * (1 - w) / rest) for c in weights}

def flip_point(weights, crit):
    """The weight for crit nearest its stated weight (grid of 0.01) at which a different option wins, or None."""
    base = max(OPTIONS, key=lambda o: total(o, weights))
    flips = [(k / 100, max(OPTIONS, key=lambda o: total(o, reweight(weights, crit, k / 100)))) for k in range(100)]
    flips = [(w, win) for w, win in flips if win != base]
    return min(flips, key=lambda f: abs(f[0] - weights[crit])) if flips else None

if __name__ == "__main__":
    print(f"{'option':26s} {'score':>5s}  measured share of weight")
    for o in OPTIONS:
        measured = sum(CRITERIA[c] for c in CRITERIA if OPTIONS[o][c][1])
        print(f"{o:26s} {total(o, CRITERIA):5.2f}  {measured:4.0%}")
    winner = max(OPTIONS, key=lambda o: total(o, CRITERIA))
    print(f"winner at stated weights: {winner}")
    print("weight needed to change the winner (others rescaled):")
    for c, w in CRITERIA.items():
        f = flip_point(CRITERIA, c)
        print(f"  {c:30s} now {w:.2f} -> " + (f"{f[0]:.2f} makes '{f[1]}' win" if f else "no weight changes the winner"))
