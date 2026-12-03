"""Live trigger eval: does a real model pick the right skill from names and descriptions alone?
Runs Kestrel's twelve routing tasks twice, with the original descriptions and with the rewritten ones
(the FIXED set in ../skill_loader.py), and reports accuracy. 24 small calls.
Run:  ANTHROPIC_API_KEY=... python3 model_trigger_eval.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import skill_loader as SL
from llm import ask, MODEL

SYSTEM = ("You are a coding agent's skill router. Below are the installed skills, one per line as 'name: description'.\n"
          "{skills}\n\nGiven the user's task, reply with exactly one skill name from the list, or NONE if no skill "
          "clearly applies. Reply with the name only.")

def run(fix):
    skills = SL.load(fix)
    listing = "\n".join(s["meta"] for s in skills.values())
    right, rows, tok = 0, [], 0
    for task, want in SL.TASKS:
        got, usage = ask(SYSTEM.format(skills=listing), task, max_tokens=600)
        got = got.split()[0].strip("`.") if got else "NONE"
        got = None if got.upper() == "NONE" else got
        ok = got == want; right += ok; tok += usage["input_tokens"] + usage["output_tokens"]
        rows.append((ok, task, want, got))
    return right, rows, tok

if __name__ == "__main__":
    print(f"model: {MODEL} (default sampling)\n")
    for label, fix in (("original descriptions", False), ("rewritten descriptions", True)):
        right, rows, tok = run(fix)
        print(f"== {label}: {right}/{len(rows)} correct ({tok} tokens) ==")
        for ok, task, want, got in rows:
            if not ok:
                print(f"   MISS  {task[:58]:<58} wanted {want or 'NONE'}, got {got or 'NONE'}")
        print()
