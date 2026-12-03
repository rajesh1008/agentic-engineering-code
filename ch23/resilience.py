"""resilience.py - the reliability primitives an agent service needs once it is a service (Chapter 23).

Standard library only. Every class takes an injectable clock and random source, so tests and simulations are
deterministic (Johnson Ch41: freeze the clock, seed anything random).

- backoff(): capped exponential backoff with no, full, equal or decorrelated jitter (Brooker, AWS 2015).
- RetryBudget: retries allowed only while they stay a bounded share of recent first attempts (SRE book Ch22;
  the AWS SDK's retry token bucket is the same idea).
- CircuitBreaker: closed / open / half-open on a failure ratio over a sliding window (Nygard; Biswas Ch9).
- Deadline: one absolute deadline carried down a call chain, checked before each stage (SRE book Ch22).
- call_with_retries(): ONE retry layer that uses all of the above and classifies errors first.
"""
import random
import time
from collections import deque


class RetryableError(Exception):
    """Transient: 429, 500, 502, 503, 529, connection reset, timeout on an idempotent call."""


class PermanentError(Exception):
    """Never retry: 400, 401, 403, 404, 422, schema violation after the bounded repair loop."""


class BreakerOpen(Exception):
    """Raised instead of calling a dependency the breaker believes is unhealthy."""


class BudgetExhausted(Exception):
    """Raised instead of retrying when retries are already too large a share of traffic."""


class DeadlineExceeded(Exception):
    pass


def backoff(attempt, base=1.0, cap=30.0, jitter="full", rng=random, prev=None):
    """Seconds to wait before retry number `attempt` (1 = first retry)."""
    exp = min(cap, base * 2 ** (attempt - 1))
    if jitter == "none":
        return exp
    if jitter == "full":
        return rng.uniform(0, exp)
    if jitter == "equal":
        return exp / 2 + rng.uniform(0, exp / 2)
    if jitter == "decorrelated":
        return min(cap, rng.uniform(base, (prev or base) * 3))
    raise ValueError(jitter)


class RetryBudget:
    """Allow a retry only if retries in the last `window` seconds stay under ratio * first attempts + floor."""

    def __init__(self, ratio=0.1, floor=10, window=60.0, clock=time.monotonic):
        self.ratio, self.floor, self.window, self.clock = ratio, floor, window, clock
        self.firsts, self.retries = deque(), deque()

    def _trim(self, now):
        for q in (self.firsts, self.retries):
            while q and q[0] <= now - self.window:
                q.popleft()

    def record_first(self):
        self.firsts.append(self.clock())

    def try_spend(self):
        now = self.clock(); self._trim(now)
        if len(self.retries) < self.ratio * len(self.firsts) + self.floor:
            self.retries.append(now)
            return True
        return False


class CircuitBreaker:
    CLOSED, OPEN, HALF_OPEN = "closed", "open", "half_open"

    def __init__(self, name, window=30.0, min_calls=20, failure_ratio=0.5, open_for=30.0, max_open=120.0,
                 probes=3, clock=time.monotonic, on_change=None):
        self.name, self.window, self.min_calls, self.failure_ratio = name, window, min_calls, failure_ratio
        self.base_open, self.open_for, self.max_open, self.probes = open_for, open_for, max_open, probes
        self.clock, self.on_change = clock, on_change or (lambda *a: None)
        self.state, self.calls, self.opened_at, self.probe_results, self.in_probe = self.CLOSED, deque(), None, [], 0

    def _set(self, state, why):
        if state != self.state:
            old, self.state = self.state, state
            self.on_change(self.clock(), self.name, old, state, why)

    def allow(self):
        """True if a call may go through now. In half-open, only `probes` calls are let through."""
        now = self.clock()
        if self.state == self.OPEN and now - self.opened_at >= self.open_for:
            self._set(self.HALF_OPEN, f"open {self.open_for:.0f} s elapsed")
            self.probe_results, self.in_probe = [], 0
        if self.state == self.OPEN:
            return False
        if self.state == self.HALF_OPEN:
            if self.in_probe >= self.probes:
                return False
            self.in_probe += 1
        return True

    def record(self, ok):
        now = self.clock()
        if self.state == self.HALF_OPEN:
            self.probe_results.append(ok)
            if not ok:
                self.open_for = min(self.max_open, self.open_for * 2)
                self.opened_at = now
                self._set(self.OPEN, f"probe failed; next open {self.open_for:.0f} s")
            elif len(self.probe_results) >= self.probes:
                self.open_for = self.base_open; self.calls.clear()
                self._set(self.CLOSED, f"{self.probes}/{self.probes} probes ok")
            return
        self.calls.append((now, ok))
        while self.calls and self.calls[0][0] <= now - self.window:
            self.calls.popleft()
        n = len(self.calls); bad = sum(1 for _, k in self.calls if not k)
        if self.state == self.CLOSED and n >= self.min_calls and bad / n >= self.failure_ratio:
            self.opened_at = now
            self._set(self.OPEN, f"{bad}/{n} failed in {self.window:.0f} s")


class Deadline:
    def __init__(self, seconds, clock=time.monotonic):
        self.clock, self.at = clock, clock() + seconds

    def left(self):
        return self.at - self.clock()

    def check(self, need=0.0, stage=""):
        if self.left() < need:
            raise DeadlineExceeded(f"{stage}: {self.left():.1f} s left, need {need:.1f} s")


def call_with_retries(fn, *, breaker, budget, deadline, max_attempts=4, base=1.0, cap=30.0, rng=random,
                      sleep=time.sleep, log=None):
    """The one retry layer. fn() raises RetryableError or PermanentError, or returns a value."""
    log = log or (lambda *a: None)
    budget.record_first()
    for attempt in range(1, max_attempts + 1):
        deadline.check(stage=f"attempt {attempt}")
        if not breaker.allow():
            raise BreakerOpen(breaker.name)
        try:
            out = fn()
        except PermanentError:
            breaker.record(True)        # the dependency answered; the request was wrong
            raise
        except RetryableError as e:
            breaker.record(False)
            if attempt == max_attempts:
                raise
            if not budget.try_spend():
                raise BudgetExhausted(str(e))
            wait = backoff(attempt, base, cap, "full", rng)
            if wait > deadline.left():
                raise DeadlineExceeded(f"retry wait {wait:.1f} s > {deadline.left():.1f} s left")
            log(attempt, str(e), wait)
            sleep(wait)
            continue
        breaker.record(True)
        return out
