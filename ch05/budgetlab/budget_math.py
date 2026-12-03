"""Closed forms for Chapter 5, "The mathematics of the context budget" (Listing 5.5). Standard library only.

Every function here is a model with stated assumptions, not a measurement of any real model or vendor. Prices are
expressed as multiples of the base (uncached) input price, so results are in "uncached-token equivalents".
"""
import math

# Prompt-caching multipliers published by one vendor (Anthropic, checked 1 Dec 2026): 5-minute cache writes cost
# 1.25x base input, 1-hour writes 2x, cache reads 0.1x (some newer models 0.05x or 0.025x). Inputs, not constants
# of nature: change them for your provider.
RHO_WRITE, RHO_READ = 1.25, 0.10


# ---- 1. The quadratic bill ------------------------------------------------------------------------------------
def window_at(F, g, t):
    """Window size before call t (t = 1..T) when a fixed load F is followed by g new tokens per turn."""
    return F + g * (t - 1)


def cumulative_input(F, g, T):
    """Total input tokens read over T calls: sum_{t=1..T} (F + g(t-1)) = F*T + g*T*(T-1)/2."""
    return F * T + g * T * (T - 1) / 2


def cached_bill(F, g, T, rho_r=RHO_READ, rho_w=RHO_WRITE):
    """Same session with an append-only history and a warm prefix cache: call 1 writes F; call t reads the
    previous prefix W_{t-1} at rho_r and writes the g new tokens at rho_w."""
    if T <= 0:
        return 0.0
    return rho_w * F + sum(rho_r * window_at(F, g, t - 1) + rho_w * g for t in range(2, T + 1))


def cached_bill_closed(F, g, T, rho_r=RHO_READ, rho_w=RHO_WRITE):
    """Closed form of cached_bill: rho_w(F + g(T-1)) + rho_r[(T-1)F + g(T-1)(T-2)/2]."""
    return rho_w * (F + g * (T - 1)) + rho_r * ((T - 1) * F + g * (T - 1) * (T - 2) / 2)


def session_bill(windows, rho_r=RHO_READ, rho_w=RHO_WRITE):
    """Bill a recorded sequence of per-call window sizes. Growth is appended (read old prefix, write the delta);
    a drop means the history was rewritten (compaction), so the whole new window is written again."""
    uncached = float(sum(windows)); cached = 0.0; prev = None; rewrites = 0
    for w in windows:
        if prev is None or w < prev:
            cached += rho_w * w
            rewrites += prev is not None
        else:
            cached += rho_r * prev + rho_w * (w - prev)
        prev = w
    return uncached, cached, rewrites


# ---- 2. When compaction pays ----------------------------------------------------------------------------------
def compaction_cost(W, S, g, h, compact, rho_r=RHO_READ, rho_w=RHO_WRITE, summary_call=0.0):
    """Input cost of the next h calls when the window now holds W tokens and each call adds g new ones.
    compact=False: keep appending; call j reads the prefix W + g*j at rho_r and writes g at rho_w.
    compact=True:  the history is replaced by a summary, leaving S tokens; call 0 writes S + g at rho_w
                   (the rewritten prefix is a cache miss), then call j reads S + g*j and writes g.
    summary_call:  input cost of producing the summary (for example one cached read of W, rho_r * W)."""
    if not compact:
        return sum(rho_r * (W + g * j) + rho_w * g for j in range(h))
    return summary_call + rho_w * (S + g) + sum(rho_r * (S + g * j) + rho_w * g for j in range(1, h))


def compaction_breakeven(W, S, rho_r=RHO_READ, rho_w=RHO_WRITE, summary_call=0.0):
    """Smallest number of calls h after which compacting has cost less than carrying on.
    Derivation: keep(h) - compact(h) = rho_r*h*(W - S) - (rho_w - rho_r)*S - summary_call  (the g terms cancel),
    which is positive once h > ((rho_w - rho_r) S + summary_call) / (rho_r (W - S))."""
    if W <= S:
        return math.inf
    x = ((rho_w - rho_r) * S + summary_call) / (rho_r * (W - S))
    return math.floor(x) + 1


# ---- 3. Attention dilution (a stylized softmax model) ----------------------------------------------------------
def softmax_weight(delta, n):
    """Weight on one relevant token whose logit exceeds each of n-1 equal distractors by delta (nats)."""
    return math.exp(delta) / (math.exp(delta) + n - 1)


def margin_needed(n, a_star):
    """Logit margin that keeps the relevant token's weight at a_star among n tokens:
    delta = ln((n - 1) a* / (1 - a*)). Grows like ln n: doubling n costs ln 2 = 0.693 nats."""
    return math.log((n - 1) * a_star / (1 - a_star))


def ssmax_weight(delta, n, s=1.0):
    """Scalable-Softmax style: logits multiplied by s*ln(n). With equal distractors the relevant weight is
    n^(s*delta) / (n^(s*delta) + n - 1), which no longer vanishes as n grows when s*delta >= 1."""
    a = n ** (s * delta)
    return a / (a + n - 1)


# ---- 4. Survival under repeated compaction -------------------------------------------------------------------
def survival(r, k):
    """Probability that one item survives k independent summaries that each keep it with probability r."""
    return r ** k


def expected_lost(m, r, k):
    """Expected number of m rules lost after k compactions: m (1 - r^k)."""
    return m * (1 - r ** k)


def p_all_survive(m, r, k):
    """Probability that all m rules survive k compactions: r^(m k)."""
    return r ** (m * k)


# ---- 5. How many chunks to retrieve --------------------------------------------------------------------------
def p_found(q, k):
    """If the needed chunk's rank is geometric with success probability q per position, P(rank <= k)."""
    return 1 - (1 - q) ** k


def optimal_k(q, value, cost_per_chunk, k_max=200):
    """Retrieve while the marginal expected value of the next chunk exceeds its cost:
    the k-th chunk adds q(1-q)^(k-1) * value, so k* = max k with q(1-q)^(k-1) value >= cost,
    i.e. k* = floor(1 + ln(cost / (q value)) / ln(1 - q))."""
    if q * value < cost_per_chunk:
        return 0
    k = math.floor(1 + math.log(cost_per_chunk / (q * value)) / math.log(1 - q))
    return max(0, min(k, k_max))
