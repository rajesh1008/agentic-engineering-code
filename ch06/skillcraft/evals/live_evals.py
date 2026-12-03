"""Live version of run_evals.py: a real model drafts each reply twice, without and with the
writing-customer-replies skill body in its context, and the same deterministic checks score both.
6 small calls.   Run:  ANTHROPIC_API_KEY=... python3 live_evals.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from llm import ask, MODEL
src = open(os.path.join(HERE, "run_evals.py")).read().split("cases = json.load")[0]
ns = {"__file__": os.path.join(HERE, "run_evals.py")}; exec(src, ns); CHECKS = ns["CHECKS"]   # reuse the same checks
skill = open(os.path.join(HERE, "writing-customer-replies", "SKILL.md")).read().split("---", 2)[2]
cases = json.load(open(os.path.join(HERE, "cases.json")))
BASE = "You are a support agent at Kestrel, a B2B reconciliation software company. Write only the reply text."
print(f"model: {MODEL}\n")
for arm, system in (("baseline", BASE), ("skill", BASE + "\n\nFollow this skill:\n" + skill)):
    passed = n = 0
    print(f"== {arm} ==")
    for c in cases:
        text, _ = ask(system, c["query"], max_tokens=1500)
        res = [(b, CHECKS[b](text)) for b in c["expected_behavior"]]
        passed += sum(ok for _, ok in res); n += len(res)
        fails = [b for b, ok in res if not ok]
        print(f"  {c['id']:<14} {sum(ok for _, ok in res)}/{len(res)}" + (f"  failed: {'; '.join(fails)}" if fails else ""))
        print("     | " + text.replace("\n", " ")[:150] + ("..." if len(text) > 150 else ""))
    print(f"  {arm} pass rate: {passed}/{n} = {passed/n:.0%}\n")
