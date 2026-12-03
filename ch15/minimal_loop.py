"""Listing 15.1: the smallest loop that runs, and the five ways one model call can end.

The 'model' is a ScriptedModel that returns pre-written responses shaped like a provider's response object
(status, output items). No network, no key. The repository is a dictionary. Run: python3 minimal_loop.py"""
import json

REPO = {
    "importers/dates.py": ["from dateutil import parser", "", "def parse_statement_date(s):",
                           "    return parser.parse(s, dayfirst=True)  # KES-912: deprecated tzinfos path"],
    "requirements/base.txt": ["Django==4.2.16", "python-dateutil==2.8.2", "psycopg2==2.9.9"],
}

def dispatch(name, args):
    """Run the tool the model asked for. Errors come back as text the model can act on, not exceptions."""
    if name == "read_file":
        lines = REPO.get(args["path"])
        if lines is None:
            return json.dumps({"error": f"cannot read {args['path']}: no such file"})
        start = args.get("start", 1)
        return json.dumps({"lines": lines[start - 1:start + 99], "total_lines": len(lines)})
    return json.dumps({"error": f"unknown tool {name}"})

class ScriptedModel:
    def __init__(self, script): self.script, self.calls = list(script), 0
    def create(self, history):
        r = self.script[min(self.calls, len(self.script) - 1)]; self.calls += 1
        return r

def call(name, **args): return {"type": "function_call", "name": name, "arguments": json.dumps(args), "call_id": f"c{name}"}
def msg(text): return {"type": "message", "content": [{"type": "output_text", "text": text}]}

def classify(resp):
    """One decision point, five named outcomes (after Biswas et al., Ch 3)."""
    if resp["status"] == "failed":
        return "failed"
    if resp["status"] == "incomplete":
        return "truncated" if resp["reason"] == "max_output_tokens" else "blocked"
    for item in resp["output"]:
        if item["type"] == "message" and any(p["type"] == "refusal" for p in item["content"]):
            return "refused"
    if any(item["type"] == "function_call" for item in resp["output"]):
        return "tool_calls"
    return "done"                      # a claim, not a verdict: verify it before you believe it

def run(model, task, max_steps=20):
    history = [{"role": "user", "content": task}]
    for step in range(1, max_steps + 1):
        resp = model.create(history)                      # 1 sampling
        outcome = classify(resp)                          # 2 read the termination signal
        print(f"  step {step}: {outcome}")
        if outcome != "tool_calls":
            text = next((p.get("text", p.get("refusal", "")) for i in resp["output"] if i["type"] == "message"
                         for p in i["content"]), "")
            return outcome, step, text
        history += resp["output"]
        for c in [i for i in resp["output"] if i["type"] == "function_call"]:
            obs = dispatch(c["name"], json.loads(c["arguments"]))   # 3 dispatch
            print(f"    {c['name']}({c['arguments']}) -> {obs[:62]}{'...' if len(obs) > 62 else ''}")
            history.append({"type": "function_call_output", "call_id": c["call_id"], "output": obs})  # 4 observe
    return "step_budget", max_steps, ""

SCENARIOS = {
    "answers after one read": [
        {"status": "completed", "output": [call("read_file", path="importers/dates.py", start=1)]},
        {"status": "completed", "output": [msg("Line 4 calls parser.parse with dayfirst=True.")]}],
    "recovers from a tool error": [
        {"status": "completed", "output": [call("read_file", path="importers/date.py", start=1)]},
        {"status": "completed", "output": [call("read_file", path="importers/dates.py", start=1)]},
        {"status": "completed", "output": [msg("Found it in importers/dates.py, line 4.")]}],
    "output cut off": [
        {"status": "incomplete", "reason": "max_output_tokens", "output": [msg("The function on line 4 of impo")]}],
    "refuses": [
        {"status": "completed", "output": [{"type": "message", "content": [{"type": "refusal",
                                             "refusal": "I can't help with that request."}]}]}],
    "never stops asking": [
        {"status": "completed", "output": [call("read_file", path="requirements/base.txt", start=1)]}],
}

if __name__ == "__main__":
    for name, script in SCENARIOS.items():
        print(f"{name}:")
        outcome, steps, text = run(ScriptedModel(script), "Find the deprecated dateutil call.", max_steps=4)
        print(f"  => {outcome} after {steps} model call(s){': ' + repr(text) if text else ''}")
