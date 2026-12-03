"""Listing 20.4: measure two model checkers that Kestrel had been trusting on assumed numbers.

A. The reviewer agent on money-path pull requests (Chapter 11, kept pending this eval in Chapter 13).
   Corpus: 64 past agent PRs with a confirmed defect + 160 clean merged PRs. For each defect we know whether the
   deterministic gates (KL007, DB grants, contract gate, fitness function, scoped reconciliation) already caught it,
   so the question is what the reviewer adds on top, and what its false flags cost Tom.
B. The dispute desk's checker (Chapter 14, det+indep design). Corpus: 150 seeded-defect drafts (30 per kind) +
   300 clean replayed drafts. Compared with the rates Listing 14.2 assumed.
Both checkers are SCRIPTED STAND-INS whose latent rates are set in LATENT_*; the lab shows what a labelled corpus
of this size can and cannot tell you about them. usage: python3 gate_eval.py"""
from world import u
from evalkit import mcnemar_exact, tasks_for_halfwidth, wilson

PR_KINDS = {   # kind: (count, P(deterministic gates catch it))
    "posting_bypass": (12, 1.00), "missing_idempotency": (10, 0.60), "period_lock": (8, 0.75),
    "test_asserts_wrong_thing": (10, 0.10), "intent_mismatch": (12, 0.00), "shared_surface": (12, 0.90),
}
LATENT_REVIEWER = {   # P(reviewer flags) per kind; "v3" = current prompt, "v4" = given the contract, asked about intent
    "v3": dict(posting_bypass=0.90, missing_idempotency=0.55, period_lock=0.50, test_asserts_wrong_thing=0.30,
               intent_mismatch=0.20, shared_surface=0.60, clean=0.11),
    "v4": dict(posting_bypass=0.85, missing_idempotency=0.50, period_lock=0.45, test_asserts_wrong_thing=0.45,
               intent_mismatch=0.65, shared_surface=0.55, clean=0.08),
}
ASSUMED_14_2 = dict(misread_fact=.80, wrong_rule=.75, missing_item=1.0, unsupported=.70, arithmetic=1.0, clean=.06)
LATENT_CHECKER = dict(misread_fact=.62, wrong_rule=.80, missing_item=1.0, unsupported=.48, arithmetic=1.0, clean=.09)
TOM_MIN_PER_FLAG = 4


def pr_corpus():
    out = []
    for kind, (n, gate_p) in PR_KINDS.items():
        for i in range(n):
            pid = f"{kind}-{i}"
            out.append(dict(id=pid, kind=kind, gate=u("gate", pid) < gate_p))
    out += [dict(id=f"clean-{i}", kind="clean", gate=False) for i in range(160)]
    return out


def reviewer(pr, version):
    return u("rev", version, pr["id"]) < LATENT_REVIEWER[version][pr["kind"]]


def checker(d):
    return u("chk", d["id"]) < LATENT_CHECKER[d["kind"]]


def pct(x, n):
    lo, hi = wilson(x, n)
    return f"{x:>3}/{n:<3} {100 * x / n:5.1f}% [{100 * lo:4.1f}-{100 * hi:5.1f}]"


def reviewer_table():
    prs = pr_corpus()
    bad = [p for p in prs if p["kind"] != "clean"]
    clean = [p for p in prs if p["kind"] == "clean"]
    missed = [p for p in bad if not p["gate"]]
    print(f"A. reviewer agent: {len(bad)} defective PRs ({len(bad) - len(missed)} already caught by deterministic gates, "
          f"{len(missed)} not), {len(clean)} clean\n")
    print(f"{'version':7} {'all defects (95% CI)':>27} {'gate-missed defects':>27} {'false flags on clean':>27} {'Tom min/100 PRs':>15}")
    for v in LATENT_REVIEWER:
        a = sum(reviewer(p, v) for p in bad)
        m = sum(reviewer(p, v) for p in missed)
        f = sum(reviewer(p, v) for p in clean)
        print(f"{v:7} {pct(a, len(bad)):>27} {pct(m, len(missed)):>27} {pct(f, len(clean)):>27} "
              f"{100 * f / len(clean) * TOM_MIN_PER_FLAG:>15.0f}")
    print("\ngate-missed defects by kind (v3 / v4 caught of present):")
    for kind in PR_KINDS:
        sub = [p for p in missed if p["kind"] == kind]
        if sub:
            print(f"  {kind:25} {sum(reviewer(p, 'v3') for p in sub)}/{len(sub)}   {sum(reviewer(p, 'v4') for p in sub)}/{len(sub)}")
    b = sum(reviewer(p, "v3") and not reviewer(p, "v4") for p in missed)
    c = sum(reviewer(p, "v4") and not reviewer(p, "v3") for p in missed)
    print(f"paired on gate-missed: v3 only {b}, v4 only {c}, exact McNemar p = {mcnemar_exact(b, c):.3f}")



def checker_table(per_kind, n_clean, when):
    drafts = [dict(id=f"S-{k}-{i}", kind=k) for k in ASSUMED_14_2 if k != "clean" for i in range(per_kind)]
    drafts += [dict(id=f"C-{i}", kind="clean") for i in range(n_clean)]
    print(f"\nB. dispute checker (det+indep), {when} corpus: {len(drafts) - n_clean} seeded defects "
          f"({per_kind} per kind), {n_clean} clean drafts\n")
    print(f"{'kind':13} {'assumed (14.2)':>14} {'measured (95% CI)':>27}  {'assumption':10} {'stand-in latent':>15}")
    for k in ASSUMED_14_2:
        sub = [d for d in drafts if d["kind"] == k]
        x = sum(checker(d) for d in sub)
        lo, hi = wilson(x, len(sub))
        verdict = "inside" if lo - 1e-9 <= ASSUMED_14_2[k] <= hi + 1e-9 else "OUTSIDE"
        label = "false flags" if k == "clean" else k
        print(f"{label:13} {ASSUMED_14_2[k]:>14.2f} {pct(x, len(sub)):>27}  {verdict:10} {LATENT_CHECKER[k]:>15.2f}")
    seeded = [d for d in drafts if d["kind"] != "clean"]
    esc = sum(not checker(d) for d in seeded)
    print(f"\nescaped seeded defects: {esc}/{len(seeded)} = {100 * esc / len(seeded):.1f}% "
          f"(Listing 14.2 assumed {100 * sum(1 - ASSUMED_14_2[k] for k in ASSUMED_14_2 if k != 'clean') / 5:.1f}%)")
    if per_kind < 100:
        print(f"cases per kind to pin a rate near 0.7 to +/-9 points: about {tasks_for_halfwidth(0.7, 0.09)}")


if __name__ == "__main__":
    reviewer_table()
    checker_table(30, 300, "February")
    checker_table(100, 600, "April")
