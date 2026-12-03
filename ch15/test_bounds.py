"""Bounds tests for kloop (after Johnson, Ch 41): a model that never converges must still stop, at the bound, on its own.
Run: python3 -m unittest test_bounds -v"""
import unittest
from kloop import Budget, Settings, run_agent

class Endless:                                    # always asks for the same tool, never finishes
    def next(self, view): return {"type": "tool", "tool": "read_file", "args": {"path": "x.py"}}
class AlwaysDone:                                 # always claims completion
    def next(self, view): return {"type": "final", "outcome": "complete", "note": "done"}
class Env:
    def __init__(self, size=10, secs=1): self.size, self.secs = size, secs
    def tool(self, n, a): return {"text": "x" * self.size, "seconds": self.secs}
    def truncate(self, raw): return raw["text"]
    def digest(self, raw): return raw["text"]
    def suite_failures(self): return ["test_x failing"]
    def acceptance_failures(self): return ["test_x failing"]
    def acceptance_ok(self): return False

def go(model, env=None, **b):
    return run_agent(env or Env(), model, Settings("t", budget=Budget(**b), verify_contract=True))

class Bounds(unittest.TestCase):
    def test_step_budget(self):
        r = go(Endless(), max_steps=5); self.assertEqual((r["status"], r["reason"], r["model_calls"]), ("stopped", "step budget", 5))
    def test_token_budget_checked_before_the_call(self):
        r = go(Endless(), Env(size=40_000), max_tokens=100_000); self.assertEqual(r["reason"], "token budget")
        self.assertLessEqual(r["tokens"], 100_000)
    def test_cost_ceiling_not_crossed(self):
        r = go(Endless(), Env(size=40_000), max_cost=0.10); self.assertEqual(r["reason"], "cost budget")
        self.assertLessEqual(r["cost"], 0.10)
    def test_wall_clock(self):
        r = go(Endless(), Env(secs=60), max_seconds=600); self.assertEqual(r["reason"], "wall-clock budget")
    def test_reinjection_cap(self):
        r = go(AlwaysDone()); self.assertEqual((r["reason"], r["reinjections"], r["model_calls"]), ("verification still failing", 2, 3))

if __name__ == "__main__":
    unittest.main()
