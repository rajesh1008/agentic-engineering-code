"""A Simpson-type reversal in pull-request metrics.

Counts are illustrative (Kestrel Ledger, Q2 2026), shaped to show the effect
Yu, Liu and Zhang report at scale (arXiv:2611.20297). Run: python3 simpson.py
"""
# (area, author, merged within two working days, total)
PRS = [
    ("docs and config", "agent", 410, 460),
    ("docs and config", "human",  52,  55),
    ("application",     "agent", 168, 280),
    ("application",     "human", 205, 310),
    ("money path",      "agent",  11,  40),
    ("money path",      "human",  98, 230),
]


def rate(rows):
    m = sum(r[2] for r in rows)
    n = sum(r[3] for r in rows)
    return m, n, m / n


def report(prs=PRS):
    lines = []
    for who in ("agent", "human"):
        m, n, r = rate([p for p in prs if p[1] == who])
        lines.append(f"pooled  {who:<5} {m:>4}/{n:<4} {r:6.1%}")
    flips = 0
    for area in dict.fromkeys(p[0] for p in prs):
        ra = rate([p for p in prs if p[0] == area and p[1] == "agent"])[2]
        rh = rate([p for p in prs if p[0] == area and p[1] == "human"])[2]
        flips += ra < rh
        lines.append(f"{area:<16} agent {ra:6.1%}  human {rh:6.1%}  "
                     f"gap {100 * (ra - rh):+5.1f} pts")
    pa = rate([p for p in prs if p[1] == "agent"])[2]
    ph = rate([p for p in prs if p[1] == "human"])[2]
    lines.append(f"pooled gap {100 * (pa - ph):+5.1f} pts; agent behind in "
                 f"{flips} of 3 areas")
    # direct standardisation: weight each area by the human mix of work
    w = {a: n for a, who, _, n in prs if who == "human"}
    tot = sum(w.values())
    std = sum(w[a] / tot * rate([p for p in prs if p[0] == a and p[1] == "agent"])[2]
              for a in w)
    lines.append(f"agent rate on the human mix of work {std:6.1%} vs human {ph:6.1%}")
    return lines


if __name__ == "__main__":
    print("\n".join(report()))
