"""Listing 29.6: what twelve candidates can and cannot tell you about an interview loop.

Two questions about Kestrel's June 2031 loop (Listing 29.5's synthetic panel, seed 94):
1. Reliability: if the same candidates met the same interviewers on another day (new scoring noise, same halo
   habits), how often would each verdict come out the same? 1,000 redraws of the two interviewers' noise.
2. Validity: how many hires would Kestrel need before a correlation between loop score and later performance could
   be told from zero? Fisher's z, two-sided 5%, 80% power, at three plausible true correlations.
The candidates and interviewers are synthetic; the arithmetic is real. Standard library only."""
import math
import random

import ladder


def rescore(cands, seed, gate_sd=0.0):
    rng = random.Random(seed)
    out = {}
    for cid, true in cands:
        means = {}
        for halo in (0.0, 0.15):                      # tom, anjali (the visiting interviewer is excluded)
            impression = sum(true.values()) / len(true) + rng.gauss(0, 0.4)
            for c in ladder.COMPETENCIES:
                s = round(min(5, max(1, (1 - halo) * true[c] + halo * impression + rng.gauss(0, 0.35))))
                means[c] = means.get(c, 0) + s / 2
        score = sum(ladder.WEIGHTS[c] * means[c] for c in ladder.COMPETENCIES) / sum(ladder.WEIGHTS.values())
        gates = all(round(true[g] + (rng.gauss(0, gate_sd) if gate_sd else 0)) >= 3 for g in ladder.GATES)
        out[cid] = ("offer" if score >= 3.4 else "hold") if gates else "no: gate"
    return out


def hires_needed(r, alpha_z=1.959964, power_z=0.841621):
    return math.ceil(((alpha_z + power_z) / math.atanh(r)) ** 2 + 3)


if __name__ == "__main__":
    cands, raters = ladder.panel()
    base = {r[0]: (("offer" if r[4] >= 3.4 else "hold") if r[3] else "no: gate")
            for r in ladder.decide(cands, raters)}
    runs = [rescore(cands, s) for s in range(1, 1001)]
    print("verdict stability over 1,000 redraws of interviewer noise (gates are not redrawn)")
    print(f"  {'cand':5} {'June verdict':13} {'same verdict':>12}   offer share")
    for cid, _ in sorted(cands, key=lambda c: c[0]):
        same = sum(r[cid] == base[cid] for r in runs) / len(runs)
        offer = sum(r[cid] == "offer" for r in runs) / len(runs)
        if base[cid] != "no: gate" or offer > 0:
            print(f"  {cid:5} {base[cid]:13} {same:12.0%}   {offer:.0%}")
    gated = sum(1 for c in base.values() if c == "no: gate")
    print(f"  {gated} candidates stopped at a gate (verdict fixed by the gate scores, not redrawn)")
    noisy = [rescore(cands, s, gate_sd=0.5) for s in range(1, 1001)]
    print("\nthe same, with the gate stages redrawn too (one interviewer each, noise sd 0.5 points)")
    for cid, _ in sorted(cands, key=lambda c: c[0]):
        same = sum(r[cid] == base[cid] for r in noisy) / len(noisy)
        offer = sum(r[cid] == "offer" for r in noisy) / len(noisy)
        if base[cid] != "no: gate" or offer >= 0.05:
            print(f"  {cid:5} {base[cid]:13} {same:12.0%}   {offer:.0%}")
    print(f"  expected offers per round: {sum(sum(v == 'offer' for v in r.values()) for r in noisy) / len(noisy):.1f}"
          f" (June: {sum(v == 'offer' for v in base.values())})")
    print("\nhires needed to tell a loop-performance correlation from zero (80% power, 5% two-sided)")
    for r in (0.2, 0.3, 0.5):
        n = hires_needed(r)
        print(f"  true r = {r:.1f}: {n:4} hires   at Kestrel's 2-3 hires a year: {n / 2.5:5.0f} years")
