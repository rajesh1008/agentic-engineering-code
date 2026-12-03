"""The statistics a skill registry needs: intervals, a regression test, a non-inferiority bound,
sample sizes, and the probability that a threshold of signing keys is compromised."""
from math import sqrt, comb
from statistics import NormalDist

_N = NormalDist()


def wilson(k, n, conf=0.95):
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (0.0, 1.0)
    z = _N.inv_cdf(1 - (1 - conf) / 2)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def regression_z(k_new, n_new, k_old, n_old):
    """One-sided two-proportion z test of H0: p_new >= p_old against H1: p_new < p_old.
    Returns (z, one-sided p-value)."""
    p1, p2 = k_new / n_new, k_old / n_old
    pp = (k_new + k_old) / (n_new + n_old)
    se = sqrt(pp * (1 - pp) * (1 / n_new + 1 / n_old))
    if se == 0:
        return 0.0, 0.5
    z = (p1 - p2) / se
    return z, _N.cdf(z)


def newcombe_lower(k_new, n_new, k_old, n_old, conf=0.90):
    """Lower limit of Newcombe's hybrid score interval for p_new - p_old (two-sided `conf`,
    so 0.90 gives a one-sided 95 percent lower bound)."""
    p1, p2 = k_new / n_new, k_old / n_old
    l1, _ = wilson(k_new, n_new, conf)
    _, u2 = wilson(k_old, n_old, conf)
    return (p1 - p2) - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)


def noninferior(k_new, n_new, k_old, n_old, margin, conf=0.90):
    """True when the new version is shown to be no worse than the old one by more than `margin`."""
    return newcombe_lower(k_new, n_new, k_old, n_old, conf) > -margin


def n_per_arm(p0, delta, alpha=0.05, power=0.8):
    """Golden tasks needed per version to detect a drop of `delta` from a pass rate of p0
    with a one-sided test at `alpha` and the given power (normal approximation)."""
    p1 = p0 - delta
    za, zb = _N.inv_cdf(1 - alpha), _N.inv_cdf(power)
    n = (za + zb) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / delta ** 2
    return int(-(-n // 1))


def p_threshold_compromise(k, n, q):
    """Probability that at least k of n independent keys are compromised, each with probability q."""
    return sum(comb(n, i) * q ** i * (1 - q) ** (n - i) for i in range(k, n + 1))


def exposure_days(detect, refresh, propagate=0.0):
    """Expected days a revoked skill is still being loaded: time to detect the problem, plus on
    average half a client refresh interval, plus publication delay. The worst case replaces
    refresh/2 with the full interval, which is what a metadata expiry bounds."""
    return detect + refresh / 2 + propagate, detect + refresh + propagate
