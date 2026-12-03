"""Where the interactive spend goes (Listing 26.10). One month of coding-agent sessions, heavy-tailed, and what a
soft cap with a forced hand-off would change. Session counts, shapes and the cap's effect are ILLUSTRATIVE.
usage: python3 sessions.py"""
import random

def month(n=1250, seed=1110):
    rnd = random.Random(seed); out = []
    for i in range(n):
        turns = int(rnd.lognormvariate(3.0, 0.7)) + 3              # median ~23 turns, long right tail
        compactions = max(0, (turns - 60) // 45)                    # long sessions compact and re-read
        gbp = 0.11 * turns * (1 + 0.012 * turns) + 1.9 * compactions
        out.append({"turns": turns, "compactions": compactions, "gbp": gbp})
    return out

def capped(sessions, cap_gbp=12.0, handoff_gbp=0.60):
    """At the cap the agent writes HANDOFF.md and a fresh session resumes: the context-growth term resets."""
    total = 0.0
    for s in sessions:
        if s["gbp"] <= cap_gbp:
            total += s["gbp"]; continue
        turns, left = s["turns"], s["turns"]
        while left > 0:                                              # split into fresh sessions of at most ~45 turns
            chunk = min(left, 45); left -= chunk
            total += 0.11 * chunk * (1 + 0.012 * chunk) + (handoff_gbp if left > 0 else 0)
    return total

if __name__ == "__main__":
    s = sorted(month(), key=lambda x: -x["gbp"]); total = sum(x["gbp"] for x in s)
    print(f"sessions {len(s)}  spend GBP {total:,.0f}  mean GBP {total / len(s):.2f}  median GBP {s[len(s) // 2]['gbp']:.2f}")
    for share in (0.01, 0.05, 0.20):
        k = int(len(s) * share)
        top = s[:k]
        print(f"  top {share:4.0%} of sessions ({k:4d}): {sum(x['gbp'] for x in top) / total:5.1%} of spend, "
              f"median {sorted(x['turns'] for x in top)[k // 2]} turns, {sum(x['compactions'] > 0 for x in top) / k:4.0%} compacted")
    c = capped(s)
    print(f"soft cap GBP 12 with hand-off: spend GBP {c:,.0f} ({c / total - 1:+.1%}); "
          f"sessions affected {sum(x['gbp'] > 12 for x in s)}")
