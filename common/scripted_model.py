"""A deterministic stand-in for a coding model.

The model is given a Task and whatever the harness chose to show it (prompt quality, repository context, sensor
feedback). It returns one of the task's candidate implementations. Each candidate carries the *kind* of mistake it
represents; the probability of producing that mistake depends on what the model could see:

  ambiguity   -> fixed by a clearer task contract (better prompt)
  convention  -> fixed by repository context (AGENTS.md-style rules)
  slip        -> random error any model makes; only feedback (tests, linters) recovers it
  hidden      -> a defect the visible tests do not reveal; only an independent check finds it

Nothing here is learned. The point is to make harness effects observable and reproducible.
"""
import random, hashlib, io, contextlib
from dataclasses import dataclass, field

BASE = {"ambiguity": 0.30, "convention": 0.25, "slip": 0.12, "hidden": 0.08}

@dataclass
class Candidate:
    kind: str          # "correct" or one of BASE's keys
    source: str        # Python source defining the task's function

@dataclass
class Task:
    tid: str
    func: str
    spec: str
    candidates: list
    visible_tests: list          # (args, expected) pairs the agent may run
    hidden_tests: list           # (args, expected) pairs only the grader runs
    contract: str = ""           # acceptance criteria text, used at prompt level >= 1
    rule: str = ""               # repository convention, used at context level >= 1

@dataclass
class View:
    """What the harness lets the model see on this attempt."""
    contract: bool = False
    rules: bool = False
    feedback: list = field(default_factory=list)   # kinds of failure reported back by sensors

class ScriptedModel:
    def __init__(self, seed=7):
        self.seed = seed
        self.calls = 0
        self.tokens = 0

    def _rng(self, task, attempt):
        h = hashlib.sha256(f"{self.seed}:{task.tid}:{attempt}".encode()).hexdigest()
        return random.Random(int(h[:12], 16))

    def complete(self, task, view, attempt=0):
        self.calls += 1
        # crude token accounting: spec + optional context + feedback
        self.tokens += 400 + (250 if view.contract else 0) + (600 if view.rules else 0) + 300 * len(view.feedback)
        rng = self._rng(task, attempt)
        p = dict(BASE)
        if view.contract:
            p["ambiguity"] *= 0.2
        if view.rules:
            p["convention"] *= 0.15
        for kind in view.feedback:          # told exactly what failed: that error becomes unlikely
            if kind in p:
                p[kind] *= 0.1
            p["slip"] *= 0.5
        by_kind = {c.kind: c for c in task.candidates}
        for kind in ("ambiguity", "convention", "slip", "hidden"):
            if kind in by_kind and rng.random() < p[kind]:
                return by_kind[kind]
        return by_kind["correct"]

def run_tests(source, func, tests):
    """Execute candidate source and run (args, expected) cases. Returns list of failure strings."""
    with contextlib.redirect_stdout(io.StringIO()):   # candidates that print() must not pollute our output
        return _run_tests(source, func, tests)

def _run_tests(source, func, tests):
    ns = {}
    try:
        exec(source, ns)
    except Exception as e:  # syntax or import error
        return [f"load error: {e!r}"]
    fails = []
    for args, expected in tests:
        try:
            got = ns[func](*args)
        except Exception as e:
            got = f"raised {type(e).__name__}"
        if isinstance(expected, str) and expected.startswith(("__same_as__:", "__differs_from__:")):
            mode, ref = expected.split(":", 1)
            ref_args = [int(x) if x.isdigit() and i == 2 else x for i, x in enumerate(ref.split("|"))]
            try:
                other = ns[func](*ref_args)
            except Exception as e:
                other = f"raised {type(e).__name__}"
            ok = (got == other) if mode == "__same_as__" else (got != other)
            if not ok:
                fails.append(f"{func}{args!r}: expected {'same key as' if mode=='__same_as__' else 'different key from'} {tuple(ref_args)!r}")
            continue
        if got != expected:
            fails.append(f"{func}{args!r}: expected {expected!r}, got {got!r}")
    return fails
