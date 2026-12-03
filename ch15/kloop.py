"""kloop: a hardened agent loop. Budgets checked before the call, the termination signal read, repetition detected,
observations shaped for the model, 'done' verified, and every stop returns a partial result instead of a crash.
Used by three_tasks.py (Listing 15.2). The model is any object with .next(view) -> action dict."""
import json, hashlib, copy
from dataclasses import dataclass, field

PRICE_IN, PRICE_OUT = 2.40, 12.00          # illustrative £ per million tokens
MODEL_SECONDS = 7                           # simulated latency of one model call

@dataclass
class Budget:
    max_steps: int = 60
    max_tokens: int = 1_500_000
    max_cost: float = 4.00                  # £
    max_seconds: float = 25 * 60
    steps: int = 0; tokens: int = 0; cost: float = 0.0; seconds: float = 0.0

    def charge(self, tok_in, tok_out, secs):
        self.steps += 1; self.tokens += tok_in + tok_out; self.seconds += secs
        self.cost += (tok_in * PRICE_IN + tok_out * PRICE_OUT) / 1e6

    def would_exceed(self, next_in, next_out=150):
        """Checked BEFORE the call, so a ceiling of £4 means £4, not £4 plus one call."""
        if self.steps + 1 > self.max_steps: return "step budget"
        if self.tokens + next_in + next_out > self.max_tokens: return "token budget"
        if self.cost + (next_in * PRICE_IN + next_out * PRICE_OUT) / 1e6 > self.max_cost: return "cost budget"
        if self.seconds + MODEL_SECONDS > self.max_seconds: return "wall-clock budget"
        return None

class RepeatGuard:
    """Three signals: the same read-only call with no write in between; too many edits to one file; the same test
    failure (or the same unreadable test output) several runs running. First signal: nudge. Second: stop."""
    def __init__(self, window=8, max_repeats=3, max_edits=6, same_failure=5):
        self.window, self.max_repeats, self.max_edits, self.same_failure = window, max_repeats, max_edits, same_failure
        self.recent, self.edits, self.fail_sigs, self.write_epoch, self.fired = [], {}, [], 0, 0

    def observe(self, action, obs_sig=None):
        name, args = action["tool"], action.get("args", {})
        if name in ("edit_file", "write_file"):
            self.write_epoch += 1
            p = args["path"]; self.edits[p] = self.edits.get(p, 0) + 1
            if self.edits[p] > self.max_edits:
                self.edits[p] = 0
                return self._fire(f"You have edited {p} more than {self.max_edits} times. Stop, re-read the file "
                                  "and the failing test, and state what is failing before you edit it again.")
        key = hashlib.sha256(f"{name}:{json.dumps(args, sort_keys=True)}:{self.write_epoch}".encode()).hexdigest()
        self.recent = (self.recent + [key])[-self.window:]
        if self.recent.count(key) >= self.max_repeats:
            self.recent = []
            return self._fire(f"You have made the same {name} call {self.max_repeats} times with nothing changed "
                              "in between. Change your approach.")
        if name == "run_tests" and obs_sig is not None:
            self.fail_sigs = (self.fail_sigs + [obs_sig])[-self.same_failure:]
            if len(self.fail_sigs) == self.same_failure and len(set(self.fail_sigs)) == 1 and obs_sig != "pass":
                self.fail_sigs = []
                return self._fire(f"The last {self.same_failure} test runs ended the same way. Your changes are not "
                                  "reaching the cause. Narrow the test run and say what you expect to see.")
        return None

    def _fire(self, message):
        self.fired += 1
        return ("stop" if self.fired >= 2 else "nudge"), message

def tokens_of(text): return max(1, len(text) // 4)

@dataclass
class Settings:
    name: str
    budget: Budget | None            # None = no budget of our own (the CI job's timeout is the only bound)
    ci_timeout_s: float = 3 * 3600
    guard: bool = False
    structured: bool = False         # digest tool output for the model, instead of the first 30,000 characters
    verify_contract: bool = False    # check the task's acceptance criteria, not just 'tests are green'
    max_reinjections: int | None = 2
    compact_at: int = 160_000        # vendor auto-compaction (Chapter 5) in every configuration

def run_agent(env, model, s: Settings):
    ctx = 2_600                      # system prompt + charter + task, always in the window
    b = copy.deepcopy(s.budget) if s.budget else Budget(max_steps=10**9, max_tokens=10**12, max_cost=10**9, max_seconds=10**9)
    guard = RepeatGuard() if s.guard else None
    view, tool_calls, reinj, compactions, nudges = [], 0, 0, 0, 0
    def stop(status, reason):
        return {"status": status, "reason": reason, "model_calls": b.steps, "tool_calls": tool_calls,
                "tokens": b.tokens, "cost": round(b.cost, 2), "minutes": round(b.seconds / 60, 1),
                "compactions": compactions, "nudges": nudges, "reinjections": reinj,
                "verified": env.acceptance_ok() if status != "killed" else None}
    while True:
        if s.budget:
            why = b.would_exceed(ctx)
            if why: return stop("stopped", why)                       # graceful: partial result, reason, numbers
        if b.seconds + MODEL_SECONDS > s.ci_timeout_s:
            return stop("killed", "CI job timeout")                   # someone else's bound: no summary, no state
        action = model.next(view)
        b.charge(ctx, 150, MODEL_SECONDS); ctx += 80
        if ctx > s.compact_at: ctx, compactions = 14_000, compactions + 1
        if action["type"] == "final":                                  # the model's claim it has finished
            if action.get("outcome") == "blocked":
                return stop("escalated", action["note"])
            failures = env.acceptance_failures() if s.verify_contract else env.suite_failures()
            if not failures:
                return stop("done", "verified" if s.verify_contract else "suite green")
            if s.max_reinjections is not None and reinj >= s.max_reinjections:
                return stop("stopped", "verification still failing")
            reinj += 1
            note = "You reported completion, but verification failed: " + "; ".join(failures) + ". Fix the cause."
            view.append({"kind": "verifier", "text": note}); ctx += tokens_of(note)
            continue
        tool_calls += 1
        raw = env.tool(action["tool"], action.get("args", {}))
        b.seconds += raw["seconds"]
        obs = env.digest(raw) if s.structured else env.truncate(raw)
        view.append({"kind": "obs", "tool": action["tool"], "args": action.get("args", {}), "text": obs})
        ctx += tokens_of(obs)
        if guard:
            sig = raw.get("signature") if action["tool"] == "run_tests" else None
            fired = guard.observe(action, sig if s.structured or sig == "pass" else hashlib.md5(obs.encode()).hexdigest())
            if fired:
                kind, message = fired
                if kind == "stop":
                    return stop("stopped", "repetition after nudge")
                nudges += 1
                view.append({"kind": "nudge", "text": message}); ctx += tokens_of(message)
