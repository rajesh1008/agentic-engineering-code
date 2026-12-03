"""Chapter 1 lab: reliable systems from unreliable components.

Three small models, all exact (closed form) and all checked by simulation:

1. escape(): a generator (the coding agent) and one or more verifiers whose
   failure rates vary with task difficulty. The probability that a defect
   escapes every check is E[e * m1 * m2 ...] over difficulty classes, not the
   product of the averages. The gap is the covariance term of Eckhardt and Lee
   (IEEE TSE, 1985).
2. majority(): k agents vote on an answer. Voting helps a lot when failures are
   independent and much less when the same tasks are hard for every voter
   (Knight and Leveson, IEEE TSE, 1986).
3. autonomy(): a transparent rule that assigns an autonomy level (Feng,
   McDonald and Zhang, arXiv:2506.12469) from reversibility, expected loss
   and whether an independent verifier exists.

All rates are ILLUSTRATIVE values chosen for Kestrel's example, not
measurements of any real model. Standard library only.
"""
from __future__ import annotations
import math, random
from dataclasses import dataclass
from typing import Sequence

@dataclass(frozen=True)
class DifficultyClass:
    name: str
    weight: float           # share of tasks in this class
    gen_error: float        # P(generator produces a defect | class)
    miss: tuple[float, ...] # P(verifier i misses the defect | class, defect)

def _check(classes: Sequence[DifficultyClass]) -> None:
    w = sum(c.weight for c in classes)
    if not math.isclose(w, 1.0, abs_tol=1e-9):
        raise ValueError(f"weights must sum to 1, got {w}")
    for c in classes:
        for p in (c.weight, c.gen_error, *c.miss):
            if not 0.0 <= p <= 1.0:
                raise ValueError(f"probability out of range in {c.name}: {p}")

def escape(classes: Sequence[DifficultyClass], verifiers: Sequence[int]) -> float:
    """Exact P(defect produced and missed by every listed verifier)."""
    _check(classes)
    total = 0.0
    for c in classes:
        term = c.weight * c.gen_error
        for v in verifiers:
            term *= c.miss[v]
        total += term
    return total

def _naive_product(classes, verifiers):
    e = sum(c.weight * c.gen_error for c in classes)
    out = e
    for v in verifiers:
        out *= sum(c.weight * c.miss[v] for c in classes)
    return out

def naive_escape(classes: Sequence[DifficultyClass], verifiers: Sequence[int]) -> float:
    """E[e] * prod_i E[m_i]: averages taken over tasks, as a dashboard would report them."""
    _check(classes)
    return _naive_product(classes, verifiers)

def covariance_gap(classes: Sequence[DifficultyClass], v: int) -> float:
    """Cov(e, m_v) over difficulty classes. escape(.,[v]) == E[e]E[m_v] + Cov."""
    e = sum(c.weight * c.gen_error for c in classes)
    m = sum(c.weight * c.miss[v] for c in classes)
    return sum(c.weight * (c.gen_error - e) * (c.miss[v] - m) for c in classes)

def simulate_escape(classes, verifiers, n=200_000, seed=7) -> float:
    rng = random.Random(seed)
    cum, acc = [], 0.0
    for c in classes:
        acc += c.weight; cum.append(acc)
    hits = 0
    for _ in range(n):
        u = rng.random()
        c = classes[next(i for i, x in enumerate(cum) if u <= x or i == len(cum) - 1)]
        if rng.random() < c.gen_error and all(rng.random() < c.miss[v] for v in verifiers):
            hits += 1
    return hits / n

# ---------------------------------------------------------------- voting
def majority_correct(q: float, k: int) -> float:
    """P(majority of k independent voters is correct), each correct w.p. q (k odd)."""
    if k % 2 == 0:
        raise ValueError("use an odd number of voters")
    need = k // 2 + 1
    return sum(math.comb(k, j) * q**j * (1 - q)**(k - j) for j in range(need, k + 1))

def majority_mixture(classes: Sequence[tuple[float, float]], k: int) -> float:
    """classes: (weight, q). Voters independent *within* a class only."""
    return sum(w * majority_correct(q, k) for w, q in classes)

# ---------------------------------------------------------------- autonomy
LEVELS = ["operator", "collaborator", "consultant", "approver", "observer"]

@dataclass(frozen=True)
class TaskClass:
    name: str
    escape_prob: float      # P(defect reaches production) with the gates in place
    loss_if_escaped: float  # cost in currency units if it does
    reversible: bool        # can the effect be undone cheaply and completely?
    independent_verifier: bool  # is there a check the agent did not write?
    spec_clear: bool        # can the outcome be stated as acceptance tests?

def autonomy(t: TaskClass, loss_budget: float = 100.0) -> str:
    """Highest autonomy level the task class can be given. Rules, in order:
    no clear spec -> the human must stay in the loop to shape it (collaborator);
    no independent verifier -> the human is the verifier (consultant at most);
    irreversible, or expected loss over budget -> a human approves effects (approver);
    otherwise -> observer (the agent acts; people watch dashboards and samples)."""
    if not t.spec_clear:
        return "collaborator"
    if not t.independent_verifier:
        return "consultant"
    if (not t.reversible) or t.escape_prob * t.loss_if_escaped > loss_budget:
        return "approver"
    return "observer"

KESTREL_CLASSES = [
    DifficultyClass("routine", 0.70, 0.05, (0.20, 0.45)),
    DifficultyClass("money-path", 0.30, 0.30, (0.70, 0.40)),
]
VERIFIER_NAMES = ["same-family reviewer agent", "independent property tests"]

KESTREL_TASKS = [
    TaskClass("tests for existing code", 0.02, 200, True, True, True),
    TaskClass("importer for a new bank format", 0.04, 1_500, True, True, True),
    TaskClass("change to matching on money paths", 0.03, 40_000, True, True, True),
    TaskClass("ledger schema migration", 0.01, 250_000, False, True, True),
    TaskClass("customer-reported 'odd totals' bug", 0.10, 5_000, True, False, False),
]

def report() -> str:
    L = []
    cls = KESTREL_CLASSES
    e = sum(c.weight * c.gen_error for c in cls)
    L.append(f"Mean generator defect rate E[e] = {e:.3f}")
    for v, name in enumerate(VERIFIER_NAMES):
        m = sum(c.weight * c.miss[v] for c in cls)
        L.append(f"[{name}] mean miss E[m] = {m:.3f}  naive escape = {naive_escape(cls,[v]):.4f}  "
                 f"exact escape = {escape(cls,[v]):.4f}  Cov(e,m) = {covariance_gap(cls,v):+.4f}  "
                 f"simulated = {simulate_escape(cls,[v]):.4f}")
    both = [0, 1]
    L.append(f"[both verifiers] naive = {naive_escape(cls,both):.4f}  exact = {escape(cls,both):.4f}  "
             f"simulated = {simulate_escape(cls,both):.4f}")
    L.append("")
    L.append(f"Majority of 3, independent, q = 0.875: {majority_correct(0.875,3):.4f}")
    L.append(f"Majority of 3, mixture (0.7 @ q=0.95, 0.3 @ q=0.70): {majority_mixture([(0.7,0.95),(0.3,0.70)],3):.4f}")
    L.append(f"Single agent, same mixture: {0.7*0.95+0.3*0.70:.4f}")
    L.append("")
    for t in KESTREL_TASKS:
        L.append(f"{t.name:38s} expected loss = {t.escape_prob*t.loss_if_escaped:9.1f}  -> {autonomy(t)}")
    return "\n".join(L)

if __name__ == "__main__":
    print(report())
