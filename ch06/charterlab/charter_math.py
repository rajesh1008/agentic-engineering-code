"""Chapter 6 charter mathematics (Lab 6B). Standard library only.

Every function is a closed form derived in Chapter 6, "The mathematics of the charter". The models are stylized:
they give directions and break-even points, not measurements of any particular model.
"""
import math

RHO_WRITE, RHO_READ = 1.25, 0.10   # cache multipliers used in Chapter 5 (one vendor, 1 Dec 2026); inputs, not constants


# ---- 1. the always-on bill -------------------------------------------------------------------------------
def always_on_uncached(F, calls, sessions=1):
    """Tokens read for a fixed load of F tokens that is re-read on every call: F * T per session."""
    return F * calls * sessions


def always_on_cached(F, calls, sessions=1, rw=RHO_WRITE, rr=RHO_READ):
    """Uncached-token equivalents with a warm prefix cache: one write, then T - 1 reads, per session."""
    return F * (rw + rr * (calls - 1)) * sessions


# ---- 2. progressive disclosure ---------------------------------------------------------------------------
def disclosure_expected(meta, bodies, probs):
    """Expected tokens per task when every skill's metadata is always loaded and skill i's body loads with prob p_i."""
    return sum(meta) + sum(p * b for p, b in zip(probs, bodies))


def paste_all(meta, bodies):
    """Tokens when every skill is pasted whole into the always-on file (its metadata is part of its body)."""
    return sum(bodies)


def breakeven_activation(m, b):
    """For one skill with metadata m and body b, disclosure loads fewer expected tokens iff m + p*b < b, i.e.
    p < 1 - m/b. Returns that threshold."""
    return 1 - m / b


# ---- 3. instruction density (stylized) ------------------------------------------------------------------
def adherence(N, a0, N0):
    """Stylized per-instruction adherence when N instructions compete: a(N) = a0 * exp(-N / N0)."""
    return a0 * math.exp(-N / N0)


def honored(N, a0, N0):
    """Expected instructions honored, H(N) = N a(N). dH/dN = a(N)(1 - N/N0) = 0 gives the maximum at N = N0."""
    return N * adherence(N, a0, N0)


def p_all_hold(a, K):
    """Probability that K independent must-hold rules all hold, each with probability a."""
    return a ** K


# ---- 4. staleness and audit cadence --------------------------------------------------------------------
def stale_fraction_avg(lam, tau):
    """Each line goes stale at hazard lam per week; a perfect audit every tau weeks fixes every stale line.
    Time-averaged stale fraction = 1 - (1 - e^(-lam tau)) / (lam tau) ~= lam tau / 2 for small lam tau."""
    x = lam * tau
    return 1 - (1 - math.exp(-x)) / x


def cadence_cost(tau, A, c, L, lam):
    """Weekly cost of a cadence: audit cost A every tau weeks plus c per stale line per week, L lines."""
    return A / tau + c * L * stale_fraction_avg(lam, tau)


def tau_star_approx(A, c, L, lam):
    """Square-root law from the small-lam*tau approximation: minimize A/tau + c L lam tau / 2."""
    return math.sqrt(2 * A / (c * L * lam))


def tau_star_exact(A, c, L, lam, lo=0.05, hi=520.0):
    """Exact minimizer of cadence_cost by golden-section search (the cost is unimodal in tau)."""
    g = (math.sqrt(5) - 1) / 2
    a, b = lo, hi
    for _ in range(200):
        x1, x2 = b - g * (b - a), a + g * (b - a)
        if cadence_cost(x1, A, c, L, lam) < cadence_cost(x2, A, c, L, lam):
            b = x2
        else:
            a = x1
    return (a + b) / 2


def residual_after_audit(lam, tau, recall):
    """Imperfect audits: a fraction `recall` of stale lines is found and fixed at each audit. The stale fraction
    just after an audit, s, obeys s' = (1 - recall)(1 - (1 - s) e^(-lam tau)); its fixed point is
    s* = (1 - recall)(1 - e^(-lam tau)) / (1 - (1 - recall) e^(-lam tau))."""
    q = math.exp(-lam * tau)
    return (1 - recall) * (1 - q) / (1 - (1 - recall) * q)


def ci_adjusted_hazard(lam, share_from_code_change, ci_recall):
    """A CI check on every change that can stale a line removes ci_recall of the hazard that comes from changes."""
    return lam * (1 - share_from_code_change * ci_recall)


# ---- 5. a skill library grows quadratically in pairs ---------------------------------------------------
def pairs(n):
    return n * (n - 1) // 2


def expected_collisions(n, q):
    """Expected number of description pairs that overlap enough to confuse a router, each with probability q."""
    return q * pairs(n)


def p_any_collision(n, q):
    return 1 - (1 - q) ** pairs(n)


def routing_cost(miss, false_fire, wrong, c_miss, c_false, c_wrong):
    """Expected cost per task from a router's error rates."""
    return miss * c_miss + false_fire * c_false + wrong * c_wrong


def wilson(k, n, z=1.96):
    """Wilson score interval for k successes in n trials (Chapter 4)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))
