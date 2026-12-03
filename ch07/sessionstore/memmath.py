"""Closed forms for Chapter 7 (memory, state and progress). Standard library only.

Every function here is derived in the chapter section "The mathematics of memory and state".
The simulation helpers at the bottom check the closed forms by Monte Carlo with a fixed seed.
"""
import math
import random


# ---- 1. What survives a handoff --------------------------------------------------------------
def survival_all(r, n, k):
    """P(all n decisions survive k handoffs), each kept independently with probability r per handoff."""
    return r ** (n * k)


def expected_lost(r, n, k):
    """Expected number of the n decisions lost after k handoffs: n(1 - r^k)."""
    return n * (1 - r ** k)


def expected_divergent(r, n, k, d):
    """Expected decisions that come back *different*: lost, then re-derived with a different answer.
    d is the probability that a lost decision is re-derived identically."""
    return n * (1 - r ** k) * (1 - d)


# ---- 2. How often to snapshot an event log ------------------------------------------------------
def snapshot_cost_per_event(k, s, c, h):
    """Expected cost per event with a snapshot every k events.
    s = cost of one snapshot, c = cost of replaying one event on resume, h = crash probability per event.
    Snapshots cost s/k per event; a crash replays the events since the last snapshot, uniform on 0..k-1,
    so its expected replay cost is c(k-1)/2."""
    return s / k + h * c * (k - 1) / 2


def snapshot_interval_opt(s, c, h):
    """Continuous optimum k* = sqrt(2s/(hc)) of snapshot_cost_per_event."""
    return math.sqrt(2 * s / (h * c))


def snapshot_interval_int(s, c, h):
    """Best integer interval (checks floor and ceil of the continuous optimum)."""
    k = snapshot_interval_opt(s, c, h)
    cands = {max(1, math.floor(k)), max(1, math.ceil(k))}
    return min(cands, key=lambda j: (snapshot_cost_per_event(j, s, c, h), j))


# ---- 3. Exactly-once effects from at-least-once delivery ----------------------------------------
def expected_duplicates(n, w):
    """Retry without a key: each of n effects falls in the crash window (effect done, record not yet
    written) with probability w and is executed again on resume."""
    return n * w


def p_key_collision(n, bits):
    """Birthday bound: probability that n random keys of `bits` random bits contain a collision,
    1 - exp(-n(n-1) / 2^(bits+1))."""
    return -math.expm1(-n * (n - 1) / 2.0 ** (bits + 1))


# ---- 4. Staleness and revalidation ---------------------------------------------------------------
def p_stale(lam, age):
    """A fact that changes as a Poisson process with rate lam is stale after `age` with prob 1-e^(-lam age)."""
    return -math.expm1(-lam * age)


def mean_stale_fraction(lam, T):
    """Average stale probability over a revalidation cycle of length T: 1 - (1 - e^(-lam T))/(lam T)."""
    x = lam * T
    if x == 0:
        return 0.0
    return 1 - (-math.expm1(-x)) / x


def revalidation_cost(T, cv, ce, q, lam, exact=True):
    """Cost per unit time: revalidation cv/T plus q reads per unit time, each wrong with the stale
    probability and costing ce. exact=False uses the first-order stale fraction lam*T/2."""
    st = mean_stale_fraction(lam, T) if exact else lam * T / 2
    return cv / T + q * ce * st


def revalidation_interval_opt(cv, ce, q, lam):
    """First-order optimum T* = sqrt(2 cv / (q ce lam))."""
    return math.sqrt(2 * cv / (q * ce * lam))


def revalidation_interval_exact(cv, ce, q, lam, lo=1e-6, hi=1e6):
    """Exact optimum of revalidation_cost by golden-section search on log T (the cost is unimodal)."""
    a, b = math.log(lo), math.log(hi)
    g = (math.sqrt(5) - 1) / 2
    f = lambda u: revalidation_cost(math.exp(u), cv, ce, q, lam)
    c_, d_ = b - g * (b - a), a + g * (b - a)
    for _ in range(200):
        if f(c_) < f(d_):
            b = d_
        else:
            a = c_
        c_, d_ = b - g * (b - a), a + g * (b - a)
    return math.exp((a + b) / 2)


# ---- 5. Why recency decay cannot replace supersession --------------------------------------------
def decay(age, half_life):
    """Recency weight 2^(-age/half_life)."""
    return 2.0 ** (-age / half_life)


def old_outranks_new(sim_old, sim_new, age_old, age_new, half_life, alpha=1.0, beta=1.0):
    """Score = alpha*similarity + beta*decay(age). True if the superseded fact still wins."""
    return alpha * sim_old + beta * decay(age_old, half_life) > alpha * sim_new + beta * decay(age_new, half_life)


def min_similarity_gap_to_overtake(age_old, age_new, half_life, alpha=1.0, beta=1.0):
    """The old fact wins whenever sim_old - sim_new exceeds (beta/alpha)(2^(-a_new/h) - 2^(-a_old/h))."""
    return beta / alpha * (decay(age_new, half_life) - decay(age_old, half_life))


# ---- 6. Poisoning exposure -----------------------------------------------------------------------
def p_poison_in_context(f, k):
    """P(at least one poisoned record among k retrieved), if retrieval samples the store at random and a
    fraction f of records are poisoned. Targeted poisoning is worse: see the text."""
    return 1 - (1 - f) ** k


def stored_poison_fraction(f, m):
    """Fraction of stored records that are poisoned after a write gate that lets poison through with
    probability m and admits every benign write: f m / (f m + 1 - f)."""
    return f * m / (f * m + 1 - f)


# ---- 7. When to abstain --------------------------------------------------------------------------
def answer_threshold(c_wrong, c_abstain):
    """Answer only when P(correct) exceeds 1 - c_abstain/c_wrong (Chow's rule with a correct answer at 0)."""
    return 1 - c_abstain / c_wrong


def expected_cost(correct, wrong, abstained, c_wrong, c_abstain):
    return wrong * c_wrong + abstained * c_abstain


def wilson(k, n, z=1.959963984540054):
    """Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


# ---- Simulations (seeded) -------------------------------------------------------------------------
def simulate_snapshot_cost(k, s, c, h, n_events=500_000, seed=7):
    """Monte Carlo of the snapshot model: returns mean cost per event."""
    rng = random.Random(seed)
    cost, since = 0.0, 0
    for i in range(1, n_events + 1):
        if rng.random() < h:              # crash after this event, before any snapshot it would trigger
            cost += c * since
        if i % k == 0:
            cost += s
            since = 0
        else:
            since += 1
    return cost / n_events


def simulate_stale_fraction(lam, T, n_reads=500_000, seed=11):
    """Monte Carlo: a fact changes as a Poisson process; it is revalidated every T; reads arrive uniformly.
    Returns the fraction of reads that see a stale value."""
    rng = random.Random(seed)
    stale = 0
    for _ in range(n_reads):
        age = rng.random() * T            # time since last revalidation
        first_change = rng.expovariate(lam)
        stale += first_change < age
    return stale / n_reads
