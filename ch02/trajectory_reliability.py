"""Chapter 2 lab: trajectory reliability beyond the independence assumption.

Four models, each in closed form and checked by seeded simulation:
  1. correlated_chain(): per-task step success p ~ Beta(a, b). Steps within a task
     share p, so P(all n steps succeed) = E[p^n] = prod_{i<n} (a+i)/(a+b+i).
  2. step_outcomes() / chain_outcomes(): an absorbing Markov chain per step with a
     checker (catch rate c), up to r retries whose success rate p_r may be lower than p
     (context contamination). Outcomes: success, silent failure, escalation.
  3. expected_steps(): expected step executions to finish n steps when each step can
     crash with probability h, restarting from the last checkpoint every k steps.
  4. residual_inconsistency(): saga-style compensation after a failure that follows
     an external effect.
All parameter values in __main__ are ILLUSTRATIVE. Standard library only.
"""
from __future__ import annotations
import math, random

# 1 ------------------------------------------------------------------
def independent_chain(p: float, n: int) -> float:
    return p ** n

def correlated_chain(a: float, b: float, n: int) -> float:
    """E[p^n] for p ~ Beta(a, b): the n-th raw moment of the Beta distribution."""
    out = 1.0
    for i in range(n):
        out *= (a + i) / (a + b + i)
    return out

def beta_for(mean: float, concentration: float) -> tuple[float, float]:
    """Beta(a, b) with the given mean; smaller concentration = more task-to-task variation."""
    return mean * concentration, (1 - mean) * concentration

def simulate_correlated(a, b, n, trials=100_000, seed=3):
    rng = random.Random(seed); ok = 0
    for _ in range(trials):
        p = rng.betavariate(a, b)
        if all(rng.random() < p for _ in range(n)):
            ok += 1
    return ok / trials

# 2 ------------------------------------------------------------------
def step_outcomes(p: float, c: float, r: int, p_retry: float | None = None) -> tuple[float, float, float]:
    """Return (ok, silent, escalate) for one step.
    attempt 0 succeeds w.p. p; a failed attempt is detected w.p. c. A detected failure
    triggers a retry (success p_retry) while retries remain, else escalation to a person.
    An undetected failure is silent: the trajectory continues on a wrong state."""
    pr = p if p_retry is None else p_retry
    ok = p; silent = (1 - p) * (1 - c); detected = (1 - p) * c
    for _ in range(r):
        ok += detected * pr
        silent += detected * (1 - pr) * (1 - c)
        detected = detected * (1 - pr) * c
    return ok, silent, detected  # remaining detected mass escalates

def chain_outcomes(p, c, r, n, p_retry=None):
    """n steps. Escalation stops the run safely; a silent failure is carried to the end
    (the end-to-end check, if any, is modeled separately)."""
    ok, silent, esc = step_outcomes(p, c, r, p_retry)
    # absorbing chain: at each step, still-clean mass splits into ok / silent / escalate.
    # once silent, later steps still run (and may escalate on their own) - we count the
    # run as silently failed unless a later step escalates it.
    clean, silent_mass, escalated = 1.0, 0.0, 0.0
    for _ in range(n):
        escalated += clean * esc + silent_mass * esc
        silent_mass = silent_mass * (1 - esc) + clean * silent
        clean = clean * ok
    return clean, silent_mass, escalated

def simulate_chain(p, c, r, n, p_retry=None, trials=60_000, seed=5):
    rng = random.Random(seed); pr = p if p_retry is None else p_retry
    counts = [0, 0, 0]
    for _ in range(trials):
        state = "clean"
        for _ in range(n):
            res = "ok" if rng.random() < p else ("det" if rng.random() < c else "silent")
            tries = 0
            while res == "det" and tries < r:
                tries += 1
                res = "ok" if rng.random() < pr else ("det" if rng.random() < c else "silent")
            if res == "det":
                state = "esc"; break
            if res == "silent":
                state = "silent"
        counts[{"clean": 0, "silent": 1, "esc": 2}[state]] += 1
    return tuple(x / trials for x in counts)

# 3 ------------------------------------------------------------------
def expected_steps(n: int, h: float, k: int | None) -> float:
    """Expected step executions to complete n steps when each execution crashes w.p. h
    and a crash returns to the last checkpoint (every k steps; None = no checkpoints).
    For a segment of length m: E = (s^-m - 1)/(1 - s), s = 1 - h."""
    s = 1 - h
    seg = lambda m: math.expm1(-m * math.log1p(-h)) / h if h > 1e-15 else float(m)  # (s^-m - 1)/(1 - s), numerically stable
    if k is None or k >= n:
        return seg(n)
    full, rem = divmod(n, k)
    return full * seg(k) + (seg(rem) if rem else 0.0)

def simulate_steps(n, h, k, trials=20_000, seed=9):
    rng = random.Random(seed); total = 0
    for _ in range(trials):
        done = 0; last_cp = 0
        while done < n:
            total += 1
            if rng.random() < h:
                done = last_cp
            else:
                done += 1
                if k and done % k == 0:
                    last_cp = done
    return total / trials

# 4 ------------------------------------------------------------------
def residual_inconsistency(p_fail_after_effect: float, q_comp: float) -> float:
    """P(the world is left inconsistent) = P(fail after an external effect) * P(compensation fails)."""
    return p_fail_after_effect * (1 - q_comp)

def report() -> str:
    L = []
    L.append("1. Correlated step success (mean p = 0.95)")
    L.append("   n   independent  Beta conc=50  Beta conc=10  (sim conc=10)")
    for n in (1, 5, 10, 20, 50):
        a50, b50 = beta_for(0.95, 50); a10, b10 = beta_for(0.95, 10)
        sim = simulate_correlated(a10, b10, n) if n in (10, 50) else float("nan")
        L.append(f"  {n:2d}   {independent_chain(0.95, n):9.3f}   {correlated_chain(a50, b50, n):10.3f}   "
                 f"{correlated_chain(a10, b10, n):10.3f}   {'' if math.isnan(sim) else f'{sim:8.3f}'}")
    L.append("")
    L.append("2. 20-step run, p = 0.95, checker catch c, one retry")
    L.append("   c     p_retry   success  silent  escalated   (simulated)")
    for c, pr in ((0.0, 0.95), (0.5, 0.95), (0.8, 0.95), (0.8, 0.70), (0.95, 0.95), (0.95, 0.70)):
        ok, si, es = chain_outcomes(0.95, c, 1, 20, pr)
        sok, ssi, ses = simulate_chain(0.95, c, 1, 20, pr)
        L.append(f"  {c:4.2f}   {pr:5.2f}    {ok:6.3f}  {si:6.3f}  {es:7.3f}     ({sok:.3f} {ssi:.3f} {ses:.3f})")
    L.append("")
    L.append("3. Expected step executions for a 50-step run, crash rate h per step")
    L.append("   h      none    k=10    k=5     k=1    (sim k=5)")
    for h in (0.005, 0.02, 0.05):
        L.append(f"  {h:5.3f}  {expected_steps(50,h,None):6.1f}  {expected_steps(50,h,10):6.1f}  "
                 f"{expected_steps(50,h,5):6.1f}  {expected_steps(50,h,1):6.1f}   ({simulate_steps(50,h,5):6.1f})")
    L.append("")
    L.append("4. Residual inconsistency, P(fail after external effect) = 0.04")
    for q in (0.0, 0.9, 0.99):
        L.append(f"   compensation success {q:4.2f} -> {residual_inconsistency(0.04, q):.4f}")
    return "\n".join(L)

if __name__ == "__main__":
    print(report())
