"""Listing 13.1: tests for the code we wrote, not the model we rent. Offline, milliseconds, no API key.
usage: python3 -m unittest -v test_harness      (LOOP_V1=1 to test the June version)"""
import unittest
from loop import (ScriptedModel, ScriptExhausted, route, run_loop, Halt, get_structured,
                  StructuredOutputError, run_steps)

TOOL = {"type": "tool", "name": "ledger_statement_fetch", "args": {"statement_id": "ST-4410"}}
DONE = {"type": "done"}


class Routing(unittest.TestCase):
    def test_error_flag_routes_to_recovery(self):
        self.assertEqual(route({"isError": True, "body": "timeout"}), "recovery")

    def test_traceback_without_flag_routes_to_recovery(self):
        self.assertEqual(route({"isError": False, "body": "Traceback (most recent call last): TimeoutError"}), "recovery")

    def test_ok_routes_forward(self):
        self.assertEqual(route({"isError": False, "body": '{"lines": 212}'}), "next")


class Bounds(unittest.TestCase):
    def test_halts_at_max_steps(self):
        never_done = ScriptedModel([{"type": "think"}] * 100)
        with self.assertRaises(Halt) as h:
            run_loop(never_done, "KES-812", max_steps=5)
        self.assertEqual((h.exception.reason, never_done.calls), ("max_steps", 5))

    def test_budget_checked_before_the_call_that_crosses_it(self):
        m = ScriptedModel([{"type": "think"}] * 10)
        with self.assertRaises(Halt) as h:
            run_loop(m, "KES-812", budget_tokens=1000, cost_per_call=400)
        self.assertEqual((h.exception.reason, m.calls), ("budget", 2))   # 800 spent; a third call would be 1,200

    def test_repeated_identical_call_breaks_the_loop(self):
        m = ScriptedModel([TOOL] * 10)
        with self.assertRaises(Halt) as h:
            run_loop(m, "KES-812")
        self.assertEqual((h.exception.reason, m.calls), ("repeated_call", 3))


class StructuredOutput(unittest.TestCase):
    def test_retries_then_succeeds(self):
        m = ScriptedModel(["Sure! Here is the plan:", '{"steps": 3', '{"steps": 3, "risk": "low"}'])
        self.assertEqual(get_structured(m, ["steps", "risk"]), {"steps": 3, "risk": "low"})

    def test_gives_up_after_max_retries(self):
        m = ScriptedModel(["not json"] * 10)
        with self.assertRaises(StructuredOutputError):
            get_structured(m, ["steps"], max_retries=2)
        self.assertEqual(m.calls, 3)


class Verification(unittest.TestCase):
    def test_done_with_failing_tests_is_not_accepted(self):
        results = iter([False, True])
        m = ScriptedModel([DONE, {"type": "think"}, DONE])
        out = run_loop(m, "KES-812", tests=lambda: next(results))
        self.assertEqual((out["status"], m.calls), ("done", 3))


class Resume(unittest.TestCase):
    def test_resume_skips_completed_steps(self):
        store = {}
        first = ScriptedModel(["parsed"])
        with self.assertRaises(ScriptExhausted):          # the "crash" after step one
            run_steps(first, ["parse", "match", "post"], store)
        second = ScriptedModel(["matched", "posted"])      # ONLY the steps that should still run
        run_steps(second, ["parse", "match", "post"], store)
        self.assertEqual((second.calls, store), (2, {"parse": "done", "match": "done", "post": "done"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
