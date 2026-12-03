"""Chapter 4 lab: measure a definition of done (Listings 4.7 and 4.8).

    python3 gatelab.py            # deterministic; compare with expected_output.txt

Kestrel numbers (the pi values, minutes, probabilities) are illustrative, not measurements.
"""
import time
from collections import Counter

import gates
import importer
import mutate
import spec_math as sm
from fixtures import july_statement

# Illustrative: the five decisions Sam's one-line KES-412 left open, and the chance an agent
# reading only the one line picks the reading Sam and Anjali meant.
KES412_DECISIONS = [
    ("keep the 2025 format working", 2, 0.67),
    ("what 'faster' means and where it is measured", 3, 0.50),
    ("which files may change (registry.py is shared)", 3, 0.60),
    ("rows with an empty reference: keep or reject", 2, 0.50),
    ("may existing importer tests be changed or deleted", 2, 0.80),
]
C_RUN = 45     # minutes of an engineer's time to run, check and review one agent branch
H_CHEAP = 4    # minutes to settle one decision while writing the contract
H_DEAR = 150   # the same question when the person who knows is away for a week


def section(title):
    print(f"\n{title}")


def main():
    names = [d[0] for d in KES412_DECISIONS]
    ks = [d[1] for d in KES412_DECISIONS]
    pis = [d[2] for d in KES412_DECISIONS]

    section("1. How vagueness branches (KES-412 one-liner, illustrative)")
    print(f"   open decisions {len(ks)}, readings {sm.readings(ks)}, ambiguity {sm.ambiguity_bits(ks):.1f} bits")
    print(f"   P(one run matches intent) = {sm.p_match(pis):.3f}; "
          f"expected engineer minutes until a matching branch = {sm.cost_until_match(C_RUN, pis):.0f}")
    print(f"   P(at least one of 3 parallel runs matches) = {1 - (1 - sm.p_match(pis)) ** 3:.3f}")

    section("2. The value of a question (each run costs 45 minutes to check)")
    print("   decision                                              pi    value of asking (min)")
    for i, n in enumerate(names):
        print(f"   {n:<52} {pis[i]:.2f}  {sm.value_of_question(C_RUN, pis, i):7.0f}")
    for h in (H_CHEAP, H_DEAR):
        asked, total = sm.plan_questions(C_RUN, pis, h)
        brute = sm.brute_force_questions(C_RUN, pis, h)
        print(f"   question cost {h:>3} min: ask {len(asked)} ({', '.join(str(i + 1) for i in asked) or 'none'}), "
              f"expected total {total:.0f} min (exhaustive search: {brute[0]:.0f})")

    section("3. What a passing gate tells you: P(change is wrong | gate passed)")
    print("   agent's P(right)   weak gate (catch 0.70)   strong gate (catch 0.95)   weak, retry-until-green r=3")
    for p in (0.9, 0.6, 0.3, 0.05):
        weak = sm.p_bad_given_pass(p, 0.95, 0.70)
        strong = sm.p_bad_given_pass(p, 0.95, 0.95)
        _, cond, wrong_end = sm.retry_until_green(p, 0.95, 0.70, 3)
        print(f"   {p:>8.2f}           {weak:>10.3f}               {strong:>10.3f}                 "
              f"{cond:.3f} (tasks ending wrong {wrong_end:.3f})")

    section("4. Many checks, one blind spot (each check catches half; 15% of defects where no check looks)")
    print("   checks  " + "  ".join(f"{n:>5}" for n in range(0, 7)))
    print("   escape  " + "  ".join(f"{sm.escape_rate([0.5] * n, 0.15):5.3f}" for n in range(0, 7)))
    print("   no blind" + " " + "  ".join(f"{sm.escape_rate([0.5] * n, 0.0):5.3f}" for n in range(0, 7)))

    section("5. Mutation analysis of four definitions of done for KES-412")
    src = open(importer.__file__, encoding="utf-8").read()
    for name, gate in gates.GATES.items():
        assert gates.run_gate(importer, gate)[0], f"{name} gate fails the real importer"
    results = {}
    for name, gate in gates.GATES.items():
        res = mutate.run(src, gate, gates.run_gate)
        results[name] = res
        k, n = sum(1 for _, killed, _ in res if killed), len(res)
        lo, hi = sm.wilson(k, n)
        print(f"   {name:<9} {len(gate)} checks  killed {k:>2}/{n}  score {k / n:5.1%}  95% Wilson CI {lo:.2f}-{hi:.2f}")
    ops = sorted({m.operator for m, _, _ in results["ticket"]})
    print("   by operator          " + "  ".join(f"{o:>7}" for o in ops))
    for name in gates.GATES:
        tot = Counter(m.operator for m, _, _ in results[name])
        kil = Counter(m.operator for m, killed, _ in results[name] if killed)
        print(f"   {name:<9} killed      " + "  ".join(f"{kil[o]:>3}/{tot[o]:<3}" for o in ops))
    for name in ("contract", "strong"):
        print(f"   survivors of the {name} gate:")
        for m, killed, _ in results[name]:
            if not killed:
                print(f"     #{m.index:<3} line {m.line:<3} {m.description}")

    section("6. How many clean results before you trust it")
    n = len(results["hardened"])
    print(f"   hardened gate killed all {n} mutants: 95% upper bound on the surviving share "
          f"{sm.zero_failure_upper(n):.3f} exact, {sm.rule_of_three(n):.3f} by the rule of three")
    for n in (10, 30, 100, 300):
        print(f"   0 escapes in {n:>3} agent changes -> escape rate below {sm.zero_failure_upper(n):.3f} "
              f"(rule of three {sm.rule_of_three(n):.3f})")

    section("7. The performance criterion, timed outside the mutation runs")
    text, _ = july_statement(n=50_000, seed=7, blank_every=0)
    t0 = time.perf_counter()
    _, txns = importer.parse(text)
    dt = time.perf_counter() - t0
    print(f"   50,000-row July statement: {len(txns)} transactions, "
          f"{'PASS' if dt < 4.0 and len(txns) == 50_000 else 'FAIL'} (criterion: under 4.0 s on the runner)")

    section("8. A stylized model of instruction load (assumption a(n) = 0.99 exp(-n/200), not a fit)")
    ns = (5, 10, 25, 50, 100, 200, 400)
    print("   rules       " + "".join(f"{n:>7}" for n in ns))
    print("   per rule    " + "".join(f"{sm.honored(n)[0] / n:7.3f}" for n in ns))
    print("   honored     " + "".join(f"{sm.honored(n)[0]:7.1f}" for n in ns))
    print("   all honored " + "".join(f"{sm.honored(n)[1]:7.3f}" for n in ns))


if __name__ == "__main__":
    main()
