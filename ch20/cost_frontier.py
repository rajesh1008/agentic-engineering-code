"""Listing 20.9: what does each correct importer cost? Cost per success (Biswas Ch10) extended to cost per ticket
resolved, for seven harness policies built from the Listing 20.1 trials: each pair with up to 1, 2 or 3 attempts,
and a cascade that tries the current pair first and the candidate on the retries.

A policy makes attempts in order. After each one the harness runs the parser it got on the ticket's two sample
statements (the only check it can see); if both reconcile, it opens the pull request and stops. If no attempt
passes, the ticket goes to an engineer. The strict grader on the six hidden statements then says whether the
accepted parser was right (a wrong one that got through is an escape). Each start trial 0-4 is used in turn, so
every recorded trial counts. Token costs come from Listing 20.1; the people costs are ILLUSTRATIVE assumptions.
Kestrel case, March 2029. Standard library only."""
import importer_eval as ie

REVIEW_GBP = 11.25      # illustrative: 15 minutes of review per opened pull request at GBP 45/hour
FALLBACK_GBP = 135.0    # illustrative: an engineer writes the importer by hand, about 3 hours
ESCAPE_GBP = 600.0      # illustrative: a wrong importer found later (correction, re-run, customer call)
POLICIES = {
    "current x1": ["current"], "current x2": ["current"] * 2, "current x3": ["current"] * 3,
    "candidate x1": ["candidate"], "candidate x2": ["candidate"] * 2, "candidate x3": ["candidate"] * 3,
    "cascade c,C,C": ["current", "candidate", "candidate"],
}


def attempts(tasks):
    """Every recorded trial: (sample check passed, strict grade on hidden, GBP of tokens)."""
    rec = {}
    for pair in ie.PAIRS:
        for t in tasks:
            for k in range(ie.K):
                spec, hooks, ktok = ie.agent(t, pair, k)
                ok = all(not ie.safe_check(st, spec, hooks) for st in t["samples"])
                rec[(pair, t["id"], k)] = (ok, ie.grade_strict(t, spec, hooks), ktok * ie.PAIRS[pair]["price"] / 1000)
    return rec


def run_policy(order, tasks, rec):
    tot = dict(tickets=0, right=0, escaped=0, fallback=0, token=0.0, attempts=0)
    for t in tasks:
        for start in range(ie.K):
            tot["tickets"] += 1
            for j, pair in enumerate(order):
                ok, right, gbp = rec[(pair, t["id"], (start + j) % ie.K)]
                tot["token"] += gbp
                tot["attempts"] += 1
                if ok:
                    tot["right" if right else "escaped"] += 1
                    break
            else:
                tot["fallback"] += 1
    n = tot["tickets"]
    opened = tot["right"] + tot["escaped"]
    people = opened * REVIEW_GBP + tot["fallback"] * FALLBACK_GBP + tot["escaped"] * ESCAPE_GBP
    return dict(resolved=tot["right"] / n, escape=tot["escaped"] / n, fallback=tot["fallback"] / n,
                tries=tot["attempts"] / n, token=tot["token"] / n, people=people / n,
                per_ticket=(tot["token"] + people) / n,
                token_per_success=tot["token"] / max(tot["right"], 1))


def frontier(rows):
    """Policies no other policy beats on both cost per ticket and escape rate."""
    return [a for a in rows if not any(b is not a and b[1]["per_ticket"] <= a[1]["per_ticket"]
                                       and b[1]["escape"] <= a[1]["escape"]
                                       and (b[1]["per_ticket"], b[1]["escape"]) != (a[1]["per_ticket"], a[1]["escape"])
                                       for b in rows)]


if __name__ == "__main__":
    tasks = ie.make_tasks()
    rec = attempts(tasks)
    for pair in ie.PAIRS:
        trials = [v for k, v in rec.items() if k[0] == pair]
        ok = [v for v in trials if v[0]]
        print(f"{pair:9}: sample check passes {len(ok)}/{len(trials)} trials; of those, strict-right "
              f"{sum(v[1] for v in ok)}; sample check fails but strict-right {sum(v[1] for v in trials if not v[0])}")
    print(f"\n48 tickets x 5 start trials = 240 ticket runs per policy (people costs illustrative)\n")
    print(f"{'policy':14} {'tries':>5} {'right':>6} {'escape':>6} {'to eng':>6} {'tokens':>7} {'GBP tok/':>8} "
          f"{'people':>7} {'GBP per':>8}")
    print(f"{'':14} {'':>5} {'':>6} {'':>6} {'':>6} {'GBP':>7} {'success':>8} {'GBP':>7} {'ticket':>8}")
    rows = [(name, run_policy(order, tasks, rec)) for name, order in POLICIES.items()]
    for name, r in rows:
        print(f"{name:14} {r['tries']:5.2f} {r['resolved']:6.1%} {r['escape']:6.1%} {r['fallback']:6.1%} "
              f"{r['token']:7.3f} {r['token_per_success']:8.3f} {r['people']:7.2f} {r['per_ticket']:8.2f}")
    print("\non the frontier (no policy is both cheaper per ticket and escapes less):",
          ", ".join(n for n, _ in frontier(rows)))
    from evalkit import wilson
    for name in ("current x3", "candidate x3"):
        e = round(dict(rows)[name]["escape"] * 240)
        lo, hi = wilson(e, 240)
        print(f"{name}: {e} escapes in 240 runs, 95% interval {lo:.1%} to {hi:.1%}")
    for cost in (0.0, 150.0, 600.0):
        ESCAPE_GBP = cost
        a, b = run_policy(POLICIES["current x3"], tasks, rec), run_policy(POLICIES["candidate x3"], tasks, rec)
        print(f"escape priced at GBP {cost:5.0f}: current x3 {a['per_ticket']:6.2f}, candidate x3 {b['per_ticket']:6.2f} per ticket")
    ESCAPE_GBP = 600.0
    share = {n: r["token"] / r["per_ticket"] for n, r in rows}
    print(f"tokens as a share of cost per ticket: {min(share.values()):.1%} to {max(share.values()):.1%}")
