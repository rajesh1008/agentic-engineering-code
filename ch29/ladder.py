"""Listing 29.5: a skills matrix read from job-posting language, an interview loop checked against it, and a scorer
that gates before it scores and tests its own panel for a halo effect.

1. Tag posting text against eight competencies with a small phrase lexicon and count what each posting asks for.
2. Check that every competency in the ladder is assessed by at least two stages of the interview loop.
3. Score candidates: two gates (explain-back, catch the agent being wrong) must reach 3 of 5 before anything else
   counts; then a weighted score. Cronbach's alpha across an interviewer's dimension scores flags a halo: if every
   dimension moves together, the interviewer is scoring an impression, not eight things.
Synthetic candidates and panel; Kestrel Ledger is an illustrative case. Standard library only.
"""
import random
import re
from statistics import pvariance

COMPETENCIES = {
    "intent":       ["specify", "specification", "acceptance", "contract", "what to ask for", "requirements"],
    "review":       ["review", "explain", "quality bar", "holding that bar", "code review", "comprehension"],
    "verification": ["test", "evaluation", "benchmark", "verify", "measurable", "evals"],
    "harness":      ["harness", "tools", "hooks", "context management", "sandbox", "guardrails", "loop"],
    "traces":       ["trace", "observability", "diagnos", "debug", "logs", "monitoring"],
    "domain":       ["ledger", "reconciliation", "payments", "finance", "bank", "accounting"],
    "governance":   ["permissions", "safety", "audit", "policy", "risk", "accountab"],
    "teaching":     ["mentor", "teach", "write up", "documentation", "share what you learn", "pair"],
}

POSTINGS = {  # short excerpts; the Pydantic lines are quoted from the posting saved in research/raw
    "Pydantic, Senior Harness Engineer (2026)":
        "The harness around it, its tools, context, memory, execution loop, safety boundaries, and feedback mechanisms. "
        "Use Logfire traces and rigorous evaluations to understand where they fail. Set and hold the quality bar for a "
        "codebase that is largely agent-written. Knowing what to ask for, how to specify a design, and how to review "
        "the result. Instrument agents, analyze production traces, create evaluations and benchmarks. Sandboxed tool "
        "execution, permissions and safety boundaries. Share what you learn in public. Good documentation.",
    "Kestrel, Software Engineer (2026 ladder)":
        "Write clean, well-tested Python and React. Build features end to end in our Django monolith. Take part in "
        "code review. Fix bugs and support production. Experience with Postgres and Celery. Interest in finance and "
        "payments a plus.",
    "Kestrel, Engineer (2031 ladder draft)":
        "Write the contract an agent works from: outcome, scope, acceptance. Review agent changes and explain them back "
        "before you approve. Debug from traces and logs. Build and measure evaluations. Improve the harness: tools, "
        "hooks, context. Know the ledger: reconciliation, payments, what a bank statement means. Work inside our policy "
        "and audit trail and say when a risk needs a person. Pair with and mentor newer engineers; write it up.",
}

LOOP = {  # stage -> competencies it assesses
    "contract exercise (45 min)":        ["intent", "domain"],
    "explain-back on a real agent PR":   ["review", "domain", "verification"],
    "catch the agent being wrong":       ["review", "verification", "traces"],
    "trace debugging":                   ["traces", "harness"],
    "harness change, paired":            ["harness", "intent", "teaching"],
    "conversation with Meera and Sam":   ["governance", "teaching"],
}
GATES = ("explain_back", "catch_wrong")
WEIGHTS = {"intent": 2, "review": 2, "verification": 2, "harness": 1, "traces": 1, "domain": 1, "governance": 1,
           "teaching": 1}


def tag(text):
    t = text.lower()
    return {c: sum(len(re.findall(re.escape(p), t)) for p in ps) for c, ps in COMPETENCIES.items()}


def coverage(loop):
    seen = {c: [s for s, cs in loop.items() if c in cs] for c in COMPETENCIES}
    return seen, [c for c, s in seen.items() if len(s) < 2]


def cronbach_alpha(rows):
    """rows: list of score vectors (one per candidate) across k dimensions."""
    k = len(rows[0])
    items = [[r[i] for r in rows] for i in range(k)]
    total = [sum(r) for r in rows]
    if pvariance(total) == 0:
        return 1.0
    return k / (k - 1) * (1 - sum(pvariance(i) for i in items) / pvariance(total))


def panel(seed=94):
    """Twelve synthetic candidates; true ability per competency; three interviewers, one of whom scores an impression."""
    rng = random.Random(seed)
    cands = []
    for i in range(12):
        base = rng.uniform(1.8, 4.2)
        true = {c: min(5, max(1, base + rng.gauss(0, 0.9))) for c in COMPETENCIES}
        true["explain_back"] = min(5, max(1, true["review"] + rng.gauss(0, 0.5)))
        true["catch_wrong"] = min(5, max(1, (true["verification"] + true["traces"]) / 2 + rng.gauss(0, 0.5)))
        cands.append((f"C{i + 1:02d}", true))
    raters = {}
    for name, halo in (("tom", 0.0), ("anjali", 0.15), ("visiting", 0.9)):
        scores = []
        for cid, true in cands:
            impression = sum(true.values()) / len(true) + rng.gauss(0, 0.4)
            s = {c: round(min(5, max(1, (1 - halo) * true[c] + halo * impression + rng.gauss(0, 0.35))))
                 for c in COMPETENCIES}
            scores.append((cid, s))
        raters[name] = scores
    return cands, raters


def decide(cands, raters):
    out = []
    for cid, true in cands:
        gates_ok = all(round(true[g]) >= 3 for g in GATES)
        mean = {c: sum(dict(raters[r])[cid][c] for r in ("tom", "anjali")) / 2 for c in COMPETENCIES}
        score = sum(WEIGHTS[c] * mean[c] for c in COMPETENCIES) / sum(WEIGHTS.values())
        out.append((cid, round(true["explain_back"]), round(true["catch_wrong"]), gates_ok, score))
    return out


if __name__ == "__main__":
    print("What each posting asks for (phrase hits per competency)")
    print("  " + " ".join(f"{c[:6]:>7}" for c in COMPETENCIES) + "  posting")
    for name, text in POSTINGS.items():
        h = tag(text)
        print("  " + " ".join(f"{h[c]:>7}" for c in COMPETENCIES) + f"  {name}")
    seen, gaps = coverage(LOOP)
    print("\nInterview loop coverage (stages assessing each competency)")
    for c, s in seen.items():
        print(f"  {c:<13} {len(s)}  {'; '.join(s)}")
    print(f"  competencies assessed by fewer than two stages: {gaps or 'none'}")
    cands, raters = panel()
    print("\nHalo check: Cronbach's alpha across the eight dimensions, per interviewer")
    for r, scores in raters.items():
        a = cronbach_alpha([[s[c] for c in COMPETENCIES] for _, s in scores])
        print(f"  {r:<9} alpha {a:.2f}  {'HALO: scores move together; do not count this panel' if a > 0.95 else 'ok'}")
    print("\nGate, then score (gates need 3 of 5; score from the two independent interviewers)")
    rows = decide(cands, raters)
    for cid, eb, cw, ok, score in sorted(rows, key=lambda r: (not r[3], -r[4])):
        verdict = ("offer" if score >= 3.4 else "hold") if ok else "no: gate"
        print(f"  {cid}  explain-back {eb}  catch-wrong {cw}  gates {'pass' if ok else 'FAIL'}  score {score:.2f}  {verdict}")
    gated_high = [r for r in rows if not r[3] and r[4] >= 3.4]
    print(f"\nCandidates who would have scored an offer without the gates: {len(gated_high)}")
