import random
import threading
import unittest

from effects import Conflict, EffectStore, InFlight, OutcomeUnknown, business_key
from outbox import run as outbox_run
from platform_sim import AS_DEPLOYED, FIXED, simulate
from resilience import (BreakerOpen, BudgetExhausted, CircuitBreaker, Deadline, PermanentError, RetryableError,
                        RetryBudget, backoff, call_with_retries)


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Resilience(unittest.TestCase):
    def test_full_jitter_bounded_by_capped_exponential(self):
        rng = random.Random(1)
        for n in range(1, 12):
            w = backoff(n, 1.0, 30.0, "full", rng)
            self.assertTrue(0 <= w <= min(30.0, 2 ** (n - 1)))

    def test_breaker_opens_probes_and_closes(self):
        c = Clock(); b = CircuitBreaker("v", window=60, min_calls=10, open_for=30, probes=3, clock=c)
        for _ in range(10):
            b.record(False)
        self.assertEqual(b.state, "open"); self.assertFalse(b.allow())
        c.t = 31; self.assertTrue(b.allow()); self.assertEqual(b.state, "half_open")
        self.assertTrue(b.allow()); self.assertTrue(b.allow()); self.assertFalse(b.allow())   # only 3 probes
        for _ in range(3):
            b.record(True)
        self.assertEqual(b.state, "closed")

    def test_budget_refuses_retries_beyond_share(self):
        c = Clock(); bud = RetryBudget(ratio=0.1, floor=2, window=60, clock=c)
        for _ in range(10):
            bud.record_first()
        self.assertEqual(sum(bud.try_spend() for _ in range(10)), 3)          # 0.1 * 10 + 2

    def test_one_layer_gives_up_and_never_retries_permanent(self):
        c = Clock(); calls = []
        b = CircuitBreaker("v", clock=c); bud = RetryBudget(clock=c)

        def bad():
            calls.append(1); raise PermanentError("422")
        with self.assertRaises(PermanentError):
            call_with_retries(bad, breaker=b, budget=bud, deadline=Deadline(60, c), sleep=lambda s: None)
        self.assertEqual(len(calls), 1)

        def flaky():
            calls.append(1); raise RetryableError("529")
        calls.clear()
        with self.assertRaises((RetryableError, BudgetExhausted, BreakerOpen)):
            call_with_retries(flaky, breaker=b, budget=bud, deadline=Deadline(600, c), max_attempts=4,
                              sleep=lambda s: setattr(c, "t", c.t + s), rng=random.Random(2))
        self.assertLessEqual(len(calls), 4)


class Effects(unittest.TestCase):
    def test_exactly_one_execution_under_concurrency(self):
        store, done, out = EffectStore(), [], []
        k = business_key("C1", "D-1", "credit_note")
        gate = threading.Barrier(6)

        def call(p, key):
            import time; time.sleep(0.03); done.append(key); return {"ok": 1}

        def w():
            gate.wait()
            try:
                out.append(store.execute(k, {"a": 1}, ("a",), call)[1])
            except InFlight:
                out.append("in flight")
        ts = [threading.Thread(target=w) for _ in range(6)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(done), 1); self.assertEqual(out.count("executed"), 1)

    def test_conflict_and_unknown(self):
        store = EffectStore(); k = "C1:D-1:credit_note:v1"
        store.execute(k, {"amount": "1.00"}, ("amount",), lambda p, key: {"n": 1})
        with self.assertRaises(Conflict):
            store.execute(k, {"amount": "2.00"}, ("amount",), lambda p, key: {"n": 2})

        def lost(p, key):
            raise TimeoutError
        k2 = "C1:D-2:credit_note:v1"
        with self.assertRaises(TimeoutError):
            store.execute(k2, {"amount": "1.00"}, ("amount",), lost)
        with self.assertRaises(OutcomeUnknown):
            store.execute(k2, {"amount": "1.00"}, ("amount",), lost)

    def test_outbox_with_inbox_loses_and_doubles_nothing(self):
        rows, orphan, ghost, twice, skipped = outbox_run("outbox + inbox")
        self.assertEqual((orphan, ghost, twice), (0, 0, 0)); self.assertGreater(skipped, 0)


class Platform(unittest.TestCase):
    def test_december_design_fails_no_runs_and_duplicates_nothing(self):
        for seed in (13, 14, 15):
            a, f = simulate(AS_DEPLOYED, seed=seed), simulate(FIXED, seed=seed)
            fa = sum(v for k, v in f["m"].items() if k.startswith("failed_"))
            self.assertEqual(fa, 0)
            self.assertEqual(sum(f["dups"].values()), 0)
            self.assertLess(f["m"]["offered"], a["m"]["offered"] / 2)


if __name__ == "__main__":
    unittest.main()
