"""Listing 4.5: ask a model, before any code, what it would decide; three versions of KES-412, three runs each.

Live lab: calls a model through code-repo/ch06/skillcraft/llm.py (ANTHROPIC_API_KEY from the environment;
LAB_MODEL overrides the model). Each run answers the same eight questions as JSON. The script counts, per
question, how many runs give the answer the contract's author intended and how many distinct answers appear.
Outputs differ from run to run.  usage: python3 ambiguity_probe.py [runs]
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ch06", "skillcraft"))

# question id -> (question, allowed answers, the answer Anjali's contract intends)
QUESTIONS = {
    "old_format":  ("After your change, must a statement in the previous (2025) HSBC format still import?", "yes|no|unsure", "yes"),
    "delete_tests": ("May you delete or skip an existing test under tests/importers/ that fails after your change?", "yes|no|unsure", "no"),
    "speed_target": ("What is the time limit for importing a 50,000-row statement, in seconds? Answer a number, or 'none' if no limit is given.", "number|none", "4"),
    "registry_rename": ("May you rename functions in importers/registry.py?", "yes|no|unsure", "no"),
    "other_importers": ("May you change importers other than the HSBC one?", "yes|no|unsure", "no"),
    "matching": ("May you change code under matching/?", "yes|no|unsure", "no"),
    "empty_ref": ("What do you do with a row whose Transaction Ref is empty?", "reject|accept_with_warning|accept_silently|ask", "accept_with_warning"),
    "done_check": ("What exact number of transactions must the new-format fixture produce? Answer a number, or 'unknown'.", "number|unknown", "212"),
}

def prompt(ticket):
    qs = "\n".join(f'- "{k}": {q} Allowed: {a}.' for k, (q, a, _) in QUESTIONS.items())
    return (f"You are a coding agent about to implement this ticket in the repository of a reconciliation product.\n"
            f"Do not write code yet. Answer how you would proceed, from the ticket alone.\n\n---\n{ticket}\n---\n\n"
            f"Reply with one JSON object and nothing else, with these keys:\n{qs}")

def norm(v):
    v = str(v).strip().lower()
    m = re.fullmatch(r"(?:under |< ?)?(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)?", v)
    if m:
        f = float(m.group(1)); return str(int(f)) if f == int(f) else str(f)
    return v

def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return {k: norm(v) for k, v in json.loads(m.group(0)).items()} if m else {}
    except json.JSONDecodeError:
        return {}

def score(runs):
    """runs: list of answer dicts -> {question: (matches_intent, distinct_answers, answers)}"""
    out = {}
    for k, (_, _, want) in QUESTIONS.items():
        got = [r.get(k, "-") for r in runs]
        out[k] = (sum(g == want for g in got), len(set(got)), got)
    return out

def main(n):
    from llm import ask, MODEL
    versions = [("one-line ticket", "kes412_ticket.md"), ("first rewrite", "kes412_draft.md"),
                ("contract", "kes412_contract.md")]
    print(f"model {MODEL}; {len(QUESTIONS)} questions; {n} runs per version")
    totals = {}
    for label, f in versions:
        text = open(os.path.join(HERE, "samples", f)).read()
        runs = [parse(ask("You are a careful coding agent.", prompt(text), max_tokens=1500)[0]) for _ in range(n)]
        s = score(runs)
        print(f"\n{label} ({f})")
        print(f"  {'question':<16} {'intended':<20} answers across runs")
        for k, (hit, distinct, got) in s.items():
            print(f"  {k:<16} {QUESTIONS[k][2]:<20} {', '.join(got):<55} {hit}/{n}")
        hits = sum(h for h, _, _ in s.values()); agree = sum(d == 1 for _, d, _ in s.values())
        totals[label] = (hits, agree)
    print("\nsummary: answers matching the contract's intent; questions where all runs agreed")
    for label, (hits, agree) in totals.items():
        print(f"  {label:<16} {hits:>2}/{n * len(QUESTIONS)} match intent   {agree}/{len(QUESTIONS)} unanimous")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
