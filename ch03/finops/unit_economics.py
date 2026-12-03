"""AI FinOps for agentic delivery: cost per accepted change, retry stopping rules,
the variance of agent spend, budgets per task class, and the rebound effect.

Chapter 3, "AI FinOps: the discipline behind the bill" and
"The mathematics of cost per accepted change" (Listing 3.9). Standard library only.

Every rate below is an illustrative input for the book's fictional Kestrel team,
in the same arbitrary currency units as Listing 3.5 (unit_cost.py). Replace them
with your own measurements before drawing conclusions.
Run:  python3 unit_economics.py
"""
import math
import random
from dataclasses import dataclass

Z95 = 1.6448536269514722          # standard normal 95th percentile


# ---------------------------------------------------------------- 1. retries
def attempts_series(q, r):
    """Expected number of attempts when each succeeds with probability q and at most r
    are made: sum_{k=1..r} (1-q)^(k-1) = (1 - (1-q)^r) / q."""
    _check_p(q, "q")
    if r < 0:
        raise ValueError("r must be >= 0")
    if q == 0:
        return float(r)
    return (1 - (1 - q) ** r) / q


def cost_per_accepted(c_attempt, q, r, c_human):
    """Expected cost of one accepted change: up to r agent attempts, each costing
    c_attempt and accepted with independent probability q; if all fail, a person does
    the change for c_human. Returns (expected cost, share finished by the agent)."""
    if c_attempt < 0 or c_human < 0:
        raise ValueError("costs must be non-negative")
    agent_share = 1 - (1 - q) ** r
    return c_attempt * attempts_series(q, r) + (1 - agent_share) * c_human, agent_share


def break_even_q(c_attempt, c_human):
    """Attempt success above which delegating pays under independence: q* = c_a / C_h.
    E[cost] - C_h = (1 - (1-q)^r) (c_a/q - C_h), so the sign does not depend on r."""
    if c_human <= 0:
        raise ValueError("c_human must be positive")
    return c_attempt / c_human


# ------------------------------------------- 2. correlated difficulty (Beta)
def beta_params(mean, concentration):
    """Beta(a, b) with the given mean and concentration a + b (as in Chapter 2)."""
    _check_p(mean, "mean")
    if not 0 < mean < 1 or concentration <= 0:
        raise ValueError("need 0 < mean < 1 and concentration > 0")
    return mean * concentration, (1 - mean) * concentration


def p_first_k_fail(a, b, k):
    """E[(1-q)^k] for q ~ Beta(a, b) = prod_{i<k} (b+i)/(a+b+i)."""
    out = 1.0
    for i in range(k):
        out *= (b + i) / (a + b + i)
    return out


def posterior_q(a, b, k):
    """Expected success of the next attempt after k failures on the same task."""
    return a / (a + b + k)


def cost_per_accepted_beta(c_attempt, a, b, r, c_human):
    """Expected cost with task-level success q ~ Beta(a, b) shared by all attempts."""
    cost = sum(c_attempt * p_first_k_fail(a, b, k) for k in range(r))
    all_fail = p_first_k_fail(a, b, r)
    return cost + all_fail * c_human, 1 - all_fail


def optimal_attempts(c_attempt, a, b, c_human, r_max=50):
    """Attempt again after k failures only while posterior_q(k) * C_h >= c_a.
    Because posterior_q falls with k, this one-step rule is optimal (monotone
    stopping problem): r* = number of k >= 0 with a/(a+b+k) >= c_a/C_h."""
    threshold = c_attempt / c_human
    r = 0
    while r < r_max and posterior_q(a, b, r) >= threshold:
        r += 1
    return r


def simulate_beta_retries(c_attempt, a, b, r, c_human, n=200_000, seed=3):
    rng = random.Random(seed)
    total = agent = 0.0
    for _ in range(n):
        q = rng.betavariate(a, b)
        for _k in range(r):
            total += c_attempt
            if rng.random() < q:
                agent += 1
                break
        else:
            total += c_human
    return total / n, agent / n


# ------------------------------------------------- 3. the variance of spend
def lognormal_from_median(median, gsd):
    """(mu, sigma) of a lognormal with the given median and geometric SD."""
    if median <= 0 or gsd < 1:
        raise ValueError("need median > 0 and gsd >= 1")
    return math.log(median), math.log(gsd)


def lognormal_moments(mu, sigma):
    m = math.exp(mu + sigma ** 2 / 2)
    v = (math.exp(sigma ** 2) - 1) * m ** 2
    return m, v


def lognormal_quantile(mu, sigma, z):
    return math.exp(mu + z * sigma)


def compound_moments(mean_n, var_n, mean_x, var_x):
    """S = X_1 + ... + X_N with N independent of the i.i.d. X_i.
    E[S] = E[N]E[X];  Var[S] = E[N]Var[X] + Var[N]E[X]^2 (law of total variance)."""
    return mean_n * mean_x, mean_n * var_x + var_n * mean_x ** 2


def _poisson(rng, lam):
    if lam < 30:                       # Knuth for small means
        limit, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= rng.random()
            if p <= limit:
                return k
            k += 1
    # transformed rejection (PTRS, Hormann 1993) for larger means
    slam, loglam = math.sqrt(lam), math.log(lam)
    b = 0.931 + 2.53 * slam
    a = -0.059 + 0.02483 * b
    inv_alpha = 1.1239 + 1.1328 / (b - 3.4)
    vr = 0.9277 - 3.6224 / (b - 2)
    while True:
        u = rng.random() - 0.5
        v = rng.random()
        us = 0.5 - abs(u)
        k = math.floor((2 * a / us + b) * u + lam + 0.43)
        if us >= 0.07 and v <= vr:
            return k
        if k < 0 or (us < 0.013 and v > us):
            continue
        if (math.log(v) + math.log(inv_alpha) - math.log(a / (us * us) + b)
                <= -lam + k * loglam - math.lgamma(k + 1)):
            return k


def simulate_month(lam, mu, sigma, months=4000, overdispersion=None, cap=None, seed=11):
    """Monthly spend samples. N ~ Poisson(lam), or a gamma-Poisson (negative binomial)
    mixture with shape `overdispersion` (Var[N] = lam + lam^2/k). Each attempt's cost
    is lognormal(mu, sigma), truncated at `cap` if given."""
    rng = random.Random(seed)
    out = []
    for _ in range(months):
        lam_m = rng.gammavariate(overdispersion, lam / overdispersion) if overdispersion else lam
        n = _poisson(rng, lam_m)
        s = 0.0
        for _i in range(n):
            x = rng.lognormvariate(mu, sigma)
            s += min(x, cap) if cap else x
        out.append(s)
    return out


def quantile(xs, p):
    ys = sorted(xs)
    i = (len(ys) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return ys[lo] + (ys[hi] - ys[lo]) * (i - lo)


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def capped_mean(mu, sigma, cap):
    """E[min(X, cap)] for X ~ lognormal(mu, sigma), and P(X > cap)."""
    if cap <= 0:
        raise ValueError("cap must be positive")
    z = (math.log(cap) - mu) / sigma
    m = math.exp(mu + sigma ** 2 / 2)
    return m * _phi(z - sigma) + cap * (1 - _phi(z)), 1 - _phi(z)


# --------------------------------------------- 4. budgets per task class
@dataclass(frozen=True)
class TaskClass:
    name: str
    attempts_per_month: float   # lambda
    token_median: float         # per attempt, currency units
    token_gsd: float            # geometric SD of per-attempt token cost
    human_min: float            # human minutes per attempt (prompting, triage, review)
    q_mean: float               # mean probability an attempt is accepted
    concentration: float        # Beta a + b: low = some tasks the agent never does
    c_human: float              # cost of doing the change by hand instead


ENG_PER_MIN = 1.20               # as in unit_cost.py
KESTREL_CLASSES = [
    TaskClass("docs and config", 150, 2.0, 2.0, 12, 0.90, 20.0, 60.0),
    TaskClass("application", 260, 9.0, 2.5, 50, 0.65, 8.0, 303.0),
    TaskClass("importers", 80, 14.0, 2.6, 62, 0.50, 4.0, 420.0),
    TaskClass("money path", 60, 22.0, 2.8, 95, 0.35, 2.0, 520.0),
]


RETRY_CEILING = 3                # harness policy: never more than three attempts per task


def class_report(tc, z_cap=2.326, r_max=RETRY_CEILING):
    mu, sigma = lognormal_from_median(tc.token_median, tc.token_gsd)
    tok_mean, tok_var = lognormal_moments(mu, sigma)
    c_att = tok_mean + tc.human_min * ENG_PER_MIN
    a, b = beta_params(tc.q_mean, tc.concentration)
    r_star = optimal_attempts(c_att, a, b, tc.c_human, r_max)
    e_cost, share = cost_per_accepted_beta(c_att, a, b, r_star, tc.c_human)
    es, vs = compound_moments(tc.attempts_per_month, tc.attempts_per_month, tok_mean, tok_var)
    cap = lognormal_quantile(mu, sigma, z_cap)
    per_task = sum(p_first_k_fail(a, b, k) for k in range(r_star))      # E[attempts per task]
    tasks = tc.attempts_per_month / per_task if per_task else 0.0
    return dict(name=tc.name, tasks=tasks, accepted=tasks * share, c_attempt=c_att, q_star=break_even_q(c_att, tc.c_human),
                r_star=r_star, cost_accepted=e_cost, agent_share=share,
                p50_attempt=tc.token_median, p95_attempt=lognormal_quantile(mu, sigma, Z95),
                cap=cap, month_mean=es, month_p95=es + Z95 * math.sqrt(vs))


def showback(invoice, tagged):
    """Allocate an invoice to classes in proportion to their tagged spend, spreading
    the untagged remainder (calls that carried no class key) the same way.
    Returns (allocation dict, untagged amount)."""
    total = sum(tagged.values())
    if total <= 0 or invoice < total:
        raise ValueError("tagged spend must be positive and not exceed the invoice")
    return {k: invoice * v / total for k, v in tagged.items()}, invoice - total


# ------------------------------------------------ 5. the rebound effect
def rebound_spend(price_factor, elasticity, base_spend=1.0):
    """Constant-elasticity demand N ~ c^(-e): spend S = c*N ~ c^(1-e).
    A price cut (factor < 1) raises total spend whenever e > 1 (Jevons)."""
    if price_factor <= 0:
        raise ValueError("price_factor must be positive")
    return base_spend * price_factor ** (1 - elasticity)


def _check_p(p, name):
    if not 0 <= p <= 1:
        raise ValueError(f"{name} must be in [0, 1]")


# ------------------------------------------------------------------ main
def main():
    reports = {tc.name: class_report(tc) for tc in KESTREL_CLASSES}
    print("1. Cost per accepted change, independent attempts (application class)")
    c_a, c_h = round(reports["application"]["c_attempt"]), 303.0
    print(f"   attempt cost {c_a:.0f}, human cost {c_h:.0f}, break-even q* = {break_even_q(c_a, c_h):.3f}")
    print("    q     r=1    r=2    r=3    r=inf   agent share (r=3)")
    for q in (0.15, 0.26, 0.40, 0.65, 0.85):
        row = [cost_per_accepted(c_a, q, r, c_h)[0] for r in (1, 2, 3)]
        inf = c_a / q
        print(f"   {q:.2f}  " + "  ".join(f"{v:5.0f}" for v in row) + f"   {inf:6.0f}"
              f"      {cost_per_accepted(c_a, q, 3, c_h)[1]:.2f}")

    print("\n2. Correlated difficulty: money-path class, q ~ Beta (mean 0.35)")
    c_a, c_h = round(reports["money path"]["c_attempt"]), 520.0
    print(f"   attempt cost {c_a:.0f}, human cost {c_h:.0f}, threshold c_a/C_h = {c_a / c_h:.3f}")
    print("   conc   q after 0,1,2,3 failures      r*   E[cost] at r*  (sim)    E[cost] r=3")
    for conc in (50.0, 8.0, 2.0):
        a, b = beta_params(0.35, conc)
        qs = " ".join(f"{posterior_q(a, b, k):.3f}" for k in range(4))
        r = optimal_attempts(c_a, a, b, c_h)
        e, _ = cost_per_accepted_beta(c_a, a, b, r, c_h)
        s, _ = simulate_beta_retries(c_a, a, b, r, c_h)
        e3, _ = cost_per_accepted_beta(c_a, a, b, 3, c_h)
        print(f"   {conc:4.0f}   {qs}     {r:2d}   {e:7.1f}      ({s:6.1f})   {e3:7.1f}")

    app = next(tc for tc in KESTREL_CLASSES if tc.name == "application")
    lam = app.attempts_per_month
    print(f"\n3. Monthly token spend, application class (lambda = {lam:.0f} attempts, median 9, gsd 2.5)")
    mu, sigma = lognormal_from_median(app.token_median, app.token_gsd)
    m, v = lognormal_moments(mu, sigma)
    print(f"   per attempt: median 9.0  mean {m:.1f}  p95 {lognormal_quantile(mu, sigma, Z95):.1f}"
          f"  CV {math.sqrt(v) / m:.2f}")
    for label, od in (("Poisson volume", None), ("bursty volume (k=8)", 8.0)):
        var_n = lam if od is None else lam + lam ** 2 / od
        es, vs = compound_moments(lam, var_n, m, v)
        sim = simulate_month(lam, mu, sigma, overdispersion=od)
        print(f"   {label:<21} E[S] {es:6.0f}  sd {math.sqrt(vs):5.0f}  normal p95 {es + Z95 * math.sqrt(vs):6.0f}"
              f"  | sim mean {sum(sim) / len(sim):6.0f}  sim p95 {quantile(sim, 0.95):6.0f}")
    for z, lab in ((Z95, "p95"), (2.326, "p99")):
        cap = lognormal_quantile(mu, sigma, z)
        cm, hit = capped_mean(mu, sigma, cap)
        print(f"   cap at per-attempt {lab} ({cap:5.1f}): mean {cm:5.2f} ({(cm - m) / m:+.1%}), attempts stopped {hit:.1%}")

    print(f"\n4. Kestrel task-class budgets (illustrative, October 2026; retry ceiling {RETRY_CEILING})")
    print(f"   {'class':<16}{'c_att':>6}{'q*':>7}{'r*':>4}{'cost/acc':>9}{'agent':>7}{'acc/mo':>7}"
          f"{'p50':>6}{'p95':>6}{'cap':>6}{'tok/mo':>7}{'mo.p95':>7}")
    for tc in KESTREL_CLASSES:
        d = reports[tc.name]
        print(f"   {d['name']:<16}{d['c_attempt']:6.0f}{d['q_star']:7.3f}{d['r_star']:4d}{d['cost_accepted']:9.0f}"
              f"{d['agent_share']:7.2f}{d['accepted']:7.0f}{d['p50_attempt']:6.1f}{d['p95_attempt']:6.1f}{d['cap']:6.0f}"
              f"{d['month_mean']:7.0f}{d['month_p95']:7.0f}")

    tagged = {k: d["month_mean"] for k, d in reports.items()}
    invoice = round(sum(tagged.values()) / (1 - 0.09), -1)
    alloc, untagged = showback(invoice, tagged)
    print(f"\n   showback of a {invoice:,.0f} invoice ({untagged:,.0f} untagged, spread pro rata):")
    print("   " + ";  ".join(f"{k} {v:,.0f}" for k, v in alloc.items()))

    print("\n5. Rebound: total spend after token prices fall to a fraction f")
    print("   elasticity   f=0.5   f=0.1")
    for e in (0.5, 1.0, 1.5):
        print(f"      {e:.1f}       {rebound_spend(0.5, e):5.2f}   {rebound_spend(0.1, e):5.2f}")


if __name__ == "__main__":
    main()
