"""Lab 6B: the mathematics of the charter. Prints the output quoted in Chapter 6. Standard library only.

Numbers marked (illustrative) are chosen to be consistent with the fictional Kestrel case; every other number is
computed here from the chapter's fixtures (../charter_nov, ../charter_dec, ../skills) or from the stated inputs.
"""
import os, sys, json, math, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import charter_math as cm, cascade as cs, router_eval as rv
import skill_loader as SL

NOV_TOKENS, DEC_ROOT_TOKENS = 16162, 775          # Listing 6.1 audit and the December root file (Figure 6.3)
CALLS, SESSIONS_PER_WEEK = 120, 60                 # (illustrative) calls per session, sessions per week at Kestrel
A0 = 0.99                                          # (illustrative) adherence with a handful of instructions
N0 = 500 / math.log(A0 / 0.68)                     # one-point anchor: a(500) = 0.68, the best IFScale model [42]
AUDIT_MIN, STALE_MIN, LAM = 60, 30, 0.01           # (illustrative) audit cost, cost per stale line-week, hazard/line/week
CODE_SHARE, CI_RECALL = 0.8, 0.75                  # (illustrative) share of staling caused by code changes; CI recall


def kestrel_rules():
    R = cs.Rule
    return [
        R("C1", "company", "**", "dependencies", "ticket + platform reviewer", lock=True),
        R("C2", "company", "**", "money-rounding", "Decimal pence, once per line, half-up"),
        R("C3", "company", "**", "test-coverage", (70, 100), lock=True),
        R("P1", "project", "ledgerd/importers/**", "dependencies", "prefer a maintained parsing library"),
        R("P0", "project", "ledgerd/posting/**,ledgerd/money.py,ledgerd/importers/**", "money-rounding",
          "Decimal pence, once per line, money.quantize()"),
        R("P2", "project", "ledgerd/matching/**", "money-rounding", "Decimal, half-up once at the invoice total",
          copied_from="kestrel-charter@1.1"),
        R("P3", "project", "ledgerd/**", "test-coverage", (85, 100)),
        R("S1", "subtree", "ledgerd/posting/**", "test-coverage", (95, 100)),
        R("L1", "local", "**", "test-coverage", (60, 100)),
        R("P4", "project", "ledgerd/**", "fast-tests", "make test-fast"),
        R("L2", "local", "ledgerd/**", "fast-tests", "make quick"),
        R("X1", "project", "ledgerd/importers/**", "statement-encoding", "UTF-8 only"),          # hypothetical pair
        R("X2", "project", "ledgerd/importers/**", "statement-encoding", "detect the encoding"),  # (see the text)
    ]


def main():
    print("1. The always-on bill (per week; uncached tokens and cached uncached-equivalents)")
    for label, F in (("November file", NOV_TOKENS), ("December root", DEC_ROOT_TOKENS)):
        u = cm.always_on_uncached(F, CALLS, SESSIONS_PER_WEEK); c = cm.always_on_cached(F, CALLS, SESSIONS_PER_WEEK)
        print(f"   {label:<14} F = {F:>6,}  uncached {u / 1e6:7.2f}M   cached {c / 1e6:6.2f}M")
    print(f"   ratio of the two loads: {NOV_TOKENS / DEC_ROOT_TOKENS:.1f}x; caching changes the price, not the ratio")
    print()

    skills = SL.load(True)
    names = sorted(skills)
    meta = [SL.tokens(skills[n]["meta"]) for n in names]
    bodies = [SL.tokens(skills[n]["body"]) for n in names]
    rows = rv.evaluate(SL.TASKS, skills)
    probs = [sum(1 for _, w, g in rows if g == n) / len(rows) for n in names]
    print("2. Progressive disclosure on the seven December skills (activation rates from the twelve tasks)")
    for n, m, b, p in zip(names, meta, bodies, probs):
        print(f"   {n:<24} meta {m:>3}  body {b:>4}  p = {p:.3f}  breakeven p* = {cm.breakeven_activation(m, b):.3f}")
    e = cm.disclosure_expected(meta, bodies, probs); pa = cm.paste_all(meta, bodies)
    print(f"   expected skill tokens per task {e:,.0f} vs {pa:,} pasted ({1 - e / pa:.0%} less); "
          f"every p is below its p*: {all(p < cm.breakeven_activation(m, b) for m, b, p in zip(meta, bodies, probs))}")
    print()

    print(f"3. Instruction density (stylized a(N) = {A0} e^(-N/{N0:.0f}), anchored at a(500) = 0.68)")
    for N in (16, 48, 150, 289, 600):
        print(f"   N = {N:>3}  a(N) = {cm.adherence(N, A0, N0):.3f}  honored = {cm.honored(N, A0, N0):6.1f}  "
              f"P(3 IRON rules all hold) = {cm.p_all_hold(cm.adherence(N, A0, N0), 3):.3f}")
    print(f"   honored instructions would peak only at N = N0 = {N0:.0f}; the must-hold rules fail long before that")
    for K in (1, 3, 10):
        if cm.p_all_hold(A0, K) < 0.9:
            print(f"   largest N keeping P({K:>2} must-hold rules all hold) >= 0.9: none (a0^{K} = {A0 ** K:.3f})")
            continue
        nmax = next(N for N in range(0, 5000) if cm.p_all_hold(cm.adherence(N, A0, N0), K) < 0.9)
        print(f"   largest N keeping P({K:>2} must-hold rules all hold) >= 0.9: {nmax - 1}")
    print()

    print("4. Staleness and audit cadence (illustrative hazard 0.01 per line per week)")
    C = os.path.join(os.path.dirname(HERE), "charter_dec")
    nrules = sum(len(re.findall(r"\*\*(?:IRON|GOLDEN|PREF)\.\*\*", open(f).read()))
                 for f in glob.glob(f"{C}/ledgerd/rules/*.md") + [f"{C}/company/AGENTS.md"])
    LDEC = 48 + nrules
    for label, L in (("November file", 903), (f"December root + {nrules} rules", LDEC)):
        ts = cm.tau_star_exact(AUDIT_MIN, STALE_MIN, L, LAM); ta = cm.tau_star_approx(AUDIT_MIN, STALE_MIN, L, LAM)
        print(f"   {label:<26} L = {L:>3}  tau* = {ts:5.2f} weeks (square-root law {ta:5.2f})  "
              f"cost {cm.cadence_cost(ts, AUDIT_MIN, STALE_MIN, L, LAM):6.1f} min/week")
    lam_ci = cm.ci_adjusted_hazard(LAM, CODE_SHARE, CI_RECALL)
    ts = cm.tau_star_exact(AUDIT_MIN, STALE_MIN, LDEC, lam_ci)
    print(f"   with the CI audit (80% of staling from code changes, 75% caught): hazard {lam_ci:.4f}, "
          f"tau* = {ts:.2f} weeks, cost {cm.cadence_cost(ts, AUDIT_MIN, STALE_MIN, LDEC, lam_ci):.1f} min/week")
    for rec in (1.0, 0.5):
        print(f"   audit recall {rec:.0%}, monthly (4.33 weeks): stale fraction left just after an audit "
              f"{cm.residual_after_audit(lam_ci, 4.33, rec):.3f}")
    print()

    print("5. The cascade, resolved (company charter v1.3.0)")
    rules = kestrel_rules()
    for path in ("ledgerd/importers/lloyds_2026_11.py", "ledgerd/matching/engine.py", "ledgerd/posting/post.py"):
        print(f"   {path}")
        for topic, (w, notes) in cs.resolve(rules, path, {"kestrel-charter": "1.3.0"}).items():
            val = w.value if w else "-"
            print(f"     {topic:<19} {(w.rid if w else 'NONE'):<5} {val}")
            for kind, msg in notes:
                print(f"       ! {kind:<11} {msg}")
    req = json.load(open(os.path.join(os.path.dirname(HERE), "charter_dec/company/required.json")))["required"]
    dec = json.load(open(os.path.join(os.path.dirname(HERE), "charter_dec/ledgerd/declarations.json")))
    print(f"   required declarations missing: {cs.missing_declarations(req, dec)}")
    print()

    print("6. The router as a classifier (December descriptions)")
    for label, tasks in (("tuning set (12)", SL.TASKS), ("held-out set (20)", rv.HELD_OUT)):
        m = rv.metrics(rv.evaluate(tasks, skills), names)
        lo, hi = cm.wilson(m["correct"], m["n"])
        cost = cm.routing_cost(m["miss"] / m["n"], m["false"] / m["n"], m["wrong"] / m["n"], 30, 5, 45)
        print(f"   {label:<18} correct {m['correct']:>2}/{m['n']}  (95% Wilson {lo:.2f}-{hi:.2f})  miss {m['miss']}  "
              f"wrong {m['wrong']}  false fire {m['false']}  expected cost {cost:.1f} min/task (illustrative costs)")
    m = rv.metrics(rv.evaluate(rv.HELD_OUT, skills), names)
    for n in names:
        tp, fp, fn = m["per"][n]
        p = tp / (tp + fp) if tp + fp else float("nan"); r = tp / (tp + fn) if tp + fn else float("nan")
        print(f"     {n:<24} precision {p:4.2f}  recall {r:4.2f}")
    print("   held-out misroutes:")
    for t, w, g in rv.evaluate(rv.HELD_OUT, skills):
        if w != g:
            print(f"     {t[:60]:<62} wanted {w or '-'}, got {g or '-'}")
    print()

    print("7. Description overlap and library growth")
    ov = rv.overlaps(skills)
    for j, a, b in ov[:3]:
        print(f"   Jaccard {j:.2f}  {a} / {b}")
    print(f"   pairs with Jaccard >= 0.10: {sum(1 for j, _, _ in ov if j >= 0.10)} of {len(ov)}")
    print("   growth, if each new pair overlaps with probability q (illustrative):")
    for n in (7, 20, 50, 100):
        cells = "  ".join(f"q={q}: E {cm.expected_collisions(n, q):5.1f}, P {cm.p_any_collision(n, q):.2f}" for q in (0.005, 0.02))
        print(f"   n = {n:>3}  pairs {cm.pairs(n):>5,}   {cells}")


if __name__ == "__main__":
    main()
