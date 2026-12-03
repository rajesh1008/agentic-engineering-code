"""Closed forms for Chapter 4, "The mathematics of intent and done" (standard library only).

1. Ambiguity: how many readings a ticket has, and the chance a run matches intent.
2. The value of a question, and the optimal set of questions to ask before a run.
3. What a passing gate tells you (Bayes), and what retry-until-green does to it.
4. Many checks with a shared blind spot.
5. How many clean results before you trust a gate: rule of three, Wilson interval.
6. A stylized model of instruction load (not a fit to any benchmark).
All Kestrel numbers used with these functions are illustrative.
"""
import math
from math import prod


def _p(x, name="probability"):
    if not 0.0 <= x <= 1.0:
        raise ValueError(f"{name} must be in [0, 1], got {x}")
    return x


# 1. ambiguity -------------------------------------------------------------------------
def readings(choices):
    """A ticket with independent open decisions, decision i having choices[i] plausible readings."""
    if any(k < 1 for k in choices):
        raise ValueError("each decision needs at least one reading")
    return prod(choices)


def p_match(pis):
    """Chance one run picks the intended reading of every decision (pi_i per decision, independent)."""
    return prod(_p(p, "pi") for p in pis)


def ambiguity_bits(choices):
    """log2 of the number of readings: the bits a contract must supply when readings are equally likely."""
    return math.log2(readings(choices))


# 2. value of a question -----------------------------------------------------------------
def cost_until_match(c_run, pis):
    """Expected cost of runs (each run + its review costs c_run) until one matches intent: c / P."""
    p = p_match(pis)
    if p == 0:
        return math.inf
    return c_run / p


def value_of_question(c_run, pis, i):
    """Saving from settling decision i before the run: (c/P)(1 - pi_i)."""
    return cost_until_match(c_run, pis) * (1 - pis[i])


def plan_questions(c_run, pis, h):
    """Questions to ask (each costs h) to minimize (c/P) * prod_{asked} pi_i + h * |asked|.

    For a fixed number m of questions the product is smallest for the m smallest pi_i, and the
    marginal saving of the next-smallest is cost_m * (1 - pi) which only falls as m grows, so the
    greedy rule "ask in order of increasing pi while the saving exceeds h" is optimal.
    Returns (indices asked, in order; expected total cost)."""
    if h < 0 or c_run < 0:
        raise ValueError("costs must be non-negative")
    order = sorted(range(len(pis)), key=lambda i: pis[i])
    cost = cost_until_match(c_run, pis)
    asked = []
    for i in order:
        saving = cost * (1 - pis[i])
        if saving <= h:
            break
        asked.append(i)
        cost = cost * pis[i]
    return asked, cost + h * len(asked)


def brute_force_questions(c_run, pis, h):
    """Exhaustive check of plan_questions for small inputs."""
    best = (math.inf, ())
    n = len(pis)
    for mask in range(1 << n):
        a = tuple(i for i in range(n) if mask >> i & 1)
        total = cost_until_match(c_run, pis) * prod(pis[i] for i in a) + h * len(a)
        best = min(best, (total, a))
    return best


# 3. what a passing gate tells you ----------------------------------------------------------
def p_bad_given_pass(p_good, sens, catch):
    """p_good: chance the agent's change is right; sens: P(gate passes | right);
    catch: P(gate fails | wrong). Returns P(wrong | gate passed)."""
    _p(p_good), _p(sens), _p(catch)
    bad_pass = (1 - p_good) * (1 - catch)
    passed = p_good * sens + bad_pass
    return bad_pass / passed if passed else 0.0


def retry_until_green(p_good, sens, catch, r):
    """Up to r independent attempts; stop at the first that passes the gate.
    Returns (P(some attempt passes), P(the accepted change is wrong | accepted), P(task ends wrong))."""
    g = p_good * sens
    b = (1 - p_good) * (1 - catch)
    pass_any = 1 - (1 - g - b) ** r
    wrong_end = b / (g + b) * pass_any if g + b else 0.0
    return pass_any, (wrong_end / pass_any if pass_any else 0.0), wrong_end


# 4. many checks, one blind spot -----------------------------------------------------------
def escape_rate(catches, blind=0.0):
    """Share of defects no check catches: a fraction `blind` lies where no check looks; the rest
    meet each check i independently, caught with probability catches[i]."""
    _p(blind, "blind")
    return blind + (1 - blind) * prod(1 - _p(d, "catch") for d in catches)


# 5. how many clean results ----------------------------------------------------------------
def zero_failure_upper(n, conf=0.95):
    """Exact one-sided upper bound on a rate when 0 of n trials failed: 1 - (1-conf)^(1/n)."""
    if n < 1:
        raise ValueError("n must be positive")
    return 1 - (1 - conf) ** (1 / n)


def rule_of_three(n):
    """Hanley and Lippman-Hand's approximation to zero_failure_upper(n, 0.95): 3/n."""
    if n < 1:
        raise ValueError("n must be positive")
    return 3 / n


def wilson(k, n, z=1.959963984540054):
    """Wilson score interval for a proportion k/n."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n and n > 0")
    ph = k / n
    den = 1 + z * z / n
    center = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return max(0.0, center - half), min(1.0, center + half)


# 6. a stylized model of instruction load ----------------------------------------------------
def honored(n, a0=0.99, n0=200.0):
    """If each of n rules is followed with probability a(n) = a0*exp(-n/n0) (an assumption, not a fit),
    returns (expected rules honored, probability every rule is honored)."""
    a = a0 * math.exp(-n / n0)
    return n * a, a ** n
