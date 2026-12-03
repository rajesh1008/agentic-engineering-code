"""The deterministic machinery of a small agent loop: routing, bounds, structured output, verification, resume.
The model is a seam: anything with .complete(prompt) -> dict. Set LOOP_V1=1 to get the June 2027 behaviour
(budget checked after the call; routing reads only the isError flag), which test_harness.py catches."""
import os, json

V1 = os.environ.get("LOOP_V1") == "1"


class ScriptExhausted(Exception):
    pass


class ScriptedModel:
    """Returns pre-written completions in order. Deterministic, free, offline. Runs off the end loudly."""
    def __init__(self, script):
        self.script, self.calls = list(script), 0

    def complete(self, prompt):
        if self.calls >= len(self.script):
            raise ScriptExhausted(f"model called {self.calls + 1} times; script has {len(self.script)}")
        out = self.script[self.calls]; self.calls += 1
        return out


def route(result):
    """Next node after a tool result."""
    if result.get("isError"):
        return "recovery"
    if not V1 and "Traceback (most recent call last)" in str(result.get("body", "")):
        return "recovery"        # defence in depth: an error dressed as success (see contract_gate, Ch11)
    return "next"


class Halt(Exception):
    def __init__(self, reason, steps):
        super().__init__(reason); self.reason, self.steps = reason, steps


def run_loop(model, task, max_steps=8, budget_tokens=10_000, cost_per_call=0, tests=lambda: True, repeat_limit=3):
    spent, steps, history = 0, 0, []
    while True:
        if steps >= max_steps:
            raise Halt("max_steps", steps)
        if not V1 and spent + cost_per_call > budget_tokens:
            raise Halt("budget", steps)                      # check BEFORE the call that would cross it
        action = model.complete(task)
        steps += 1; spent += cost_per_call
        if V1 and spent > budget_tokens:
            raise Halt("budget", steps)                      # v1: paid for the call, then noticed
        if action.get("type") == "tool":
            key = (action["name"], json.dumps(action.get("args", {}), sort_keys=True))
            history.append(key)
            if len(history) >= repeat_limit and len(set(history[-repeat_limit:])) == 1:
                raise Halt("repeated_call", steps)
        if action.get("type") == "done":
            if tests():
                return {"steps": steps, "spent": spent, "status": "done"}
            task = task + "\n[verifier] tests failing; 'done' not accepted"


class StructuredOutputError(Exception):
    pass


def get_structured(model, required, max_retries=2):
    for attempt in range(max_retries + 1):
        raw = model.complete("return JSON with keys " + ",".join(required))
        try:
            obj = json.loads(raw)
            if all(k in obj for k in required):
                return obj
        except (TypeError, ValueError):
            pass
    raise StructuredOutputError(f"no valid output after {max_retries + 1} attempts")


def run_steps(model, steps, store):
    """Run named steps in order, checkpointing each; on resume, skip what the store says is done."""
    for name in steps:
        if store.get(name) == "done":
            continue
        model.complete(name)
        store[name] = "done"
    return store
