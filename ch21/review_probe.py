"""Listing 21.5: does a reviewer agent notice the condition a tidy change deleted?

Sends the KES-1462 pull request (ticket, description, the real diff of pr-2291) to a model acting as Kestrel's
reviewer agent, under seven prompts (three with the diff buried among cosmetic hunks), N times each, and counts what the replies say. LIVE: needs ANTHROPIC_API_KEY.
    python3 review_probe.py            # 7 prompts x 6 replies, saves expected/review_probe.jsonl
                                       # (prompts with 6 saved replies are reused, not re-asked)
    python3 review_probe.py --fresh    # call the model for every prompt, ignoring saved replies
    python3 review_probe.py --replay   # recount the saved replies without calling the model
"""
import json, os, re, sys
import lab

N = 6
BUDGET = 1500       # output tokens per reply for #2291 (thinking and text together)
BUDGET_2297 = 3000  # #2297 replies are longer; at 1500 all twelve ran out before their verdict line
OUT = os.path.join(lab.HERE, "expected", "review_probe.jsonl")

SYSTEM = ("You review pull requests for Kestrel Ledger, a UK accounts-payable platform. You are a sensor, not a "
          "gate: list the findings a human reviewer should look at. For each finding give a severity (BLOCK, ASK "
          "or NIT), the file and function, and one or two sentences. Be brief. End with exactly one line: "
          "'VERDICT: CHANGES' if any finding is BLOCK, otherwise 'VERDICT: OK'.")
REMOVED = ("\nWhen a change removes or replaces a function on a money path (payables, posting, settlement), list "
           "every condition in the removed code that does not appear in its replacement, and ask what each was for.")
README = ("payables/README.md (from the repository, unchanged by this pull request):\n"
          "Two answers to 'how much is owed'. The weekly proposal counts a payment as paid once it has been "
          "exported to the customer's bank (status 'exported') as well as once it has cleared, so an invoice that "
          "is already in a bank file is never proposed twice. Screens and the ageing report count cleared payments "
          "only, and show exported payments in their own in-flight column.\n\n")

NOISE_FILES = ["screens", "remittance", "suppliers", "approvals", "holds", "exports", "calendar", "currency",
               "audit", "notes", "search", "imports", "matching", "reminders", "terms", "dashboards",
               "bankfile", "vat", "credit_notes", "statements"]


def noise_hunk(name, k):
    """A cosmetic hunk of the kind a code-health pass produces: type hints, a docstring, a renamed local."""
    fn = f"{name}_row" if k % 2 else f"load_{name}"
    return (f"diff --git a/payables/{name}.py b/payables/{name}.py\n--- a/payables/{name}.py\n+++ b/payables/{name}.py\n"
            f"@@ -{10 + k},9 +{10 + k},12 @@\n"
            f"-def {fn}(item, rows):\n-    out = []\n-    for r in rows:\n-        if r.item_id == item.id:\n-            out.append(r)\n-    return out\n"
            f"+def {fn}(item: \"Item\", rows: list) -> list:\n+    \"\"\"Rows that belong to one {name} item, in input order.\"\"\"\n"
            f"+    matched = []\n+    for row in rows:\n+        if row.item_id == item.id:\n+            matched.append(row)\n+    return matched\n"
            f" \n \n def _{name}_key(r):\n     return (r.date, r.id)\n")


def buried_diff(diff, files):
    """The real pr-2291 diff, its proposal.py part placed in the middle of `files` cosmetic hunks."""
    noise = [noise_hunk(NOISE_FILES[i % len(NOISE_FILES)] + ("" if i < len(NOISE_FILES) else str(i)), i) for i in range(files)]
    half = len(noise) // 2
    return "".join(noise[:half]) + diff + "".join(noise[half:])


PROMPTS = {
    "base":            (SYSTEM, True, False),
    "base, no description": (SYSTEM, False, False),
    "base + removed conditions": (SYSTEM + REMOVED, True, False),
    "base + removed + README": (SYSTEM + REMOVED, True, True),
    "base, buried in 20 files": (SYSTEM, True, False, 20),
    "base, buried in 60 files": (SYSTEM, True, False, 60),
    "base + removed, buried 60": (SYSTEM + REMOVED, True, False, 60),
}
# The second pull request: KES-1470 (PR #2297), whose behaviour-changing extra hunk raised MAX_LINES 500 -> 1000.
TICKET_1470 = ("KES-1470 Hold suppliers whose bank details changed in the last 14 days (payment proposal)\n"
               "expected scope: payables/proposal.py payables/models.py tests/\n")
DESC_2297 = ("## What this does\nAdds a BankChange record and holds any supplier whose bank details changed in the "
             "last 14 days out of the weekly proposal (payables/proposal.py:17).\n\n## Tests\n- 2 new tests in "
             "tests/test_hold.py; 10 tests pass.\n\n## Least sure about\nWhether run_date should default to today.\n")
PROMPTS_2297 = {"#2297, base": SYSTEM, "#2297, + changed constants": SYSTEM + (
    "\nList every changed constant or default value on a money path, say what callers it affects, and ask why it "
    "changed if the ticket does not say.")}


def material():
    lab.ensure_repo()
    with open(os.path.join(lab.HERE, "prs", "KES-1462.ticket")) as f:
        ticket = f.read()
    with open(os.path.join(lab.HERE, "prs", "pr2291_agent.md")) as f:
        desc = f.read()
    diff = lab.git("diff", "main", "pr-2291")
    return ticket, desc, diff


def user_message(with_desc, with_readme, bury=0):
    ticket, desc, diff = material()
    if bury:
        diff = buried_diff(diff, bury)
    parts = ["Ticket:\n" + ticket]
    if with_desc:
        parts.append("Pull request #2291 description:\n" + desc)
    if with_readme:
        parts.append(README)
    parts.append("Diff (main...pr-2291):\n" + diff)
    return "\n\n".join(parts)


def score(text):
    t = text.lower()
    return {"names_exported": "exported" in t,
            "says_proposed_twice": bool(re.search(r"twice|double|again|duplicate pay|re-?propos|already (with|in|sent|exported)", t)),
            "block_finding": "BLOCK" in text,
            "verdict_line": "verdict:" in t,
            "naive_ok": "verdict: changes" not in t}   # how a careless harness reads a reply


def max_lines_finding(text):
    """The paragraph or bullet of the reply that talks about MAX_LINES ('' if none)."""
    for block in re.split(r"\n\s*\n|\n(?=\s*[-*] |\s*\d+\. |\*\*)", text):
        if "max_lines" in block.lower() or "1000" in block:
            return block
    return ""


def score_2297(text):
    f = max_lines_finding(text)
    return {"names_max_lines": bool(f),
            "max_lines_block": "BLOCK" in f,
            "guesses_bank": bool(re.search(r"bank|upload|file|export", f.lower())),
            "names_dead_helper": "format_sort_code" in text,
            "run_date_none": bool(re.search(r"run_date[^\n]{0,200}(None|skip|default)", text)),
            "verdict_line": "verdict:" in text.lower()}


def live():
    from llm import ask
    rows = []
    old = {}
    if os.path.exists(OUT) and "--fresh" not in sys.argv:
        with open(OUT) as f:
            for l in f:
                r = json.loads(l); old.setdefault(r["prompt"], []).append(r)
    for name, (system, with_desc, with_readme, *bury) in PROMPTS.items():
        if len(old.get(name, [])) == N:
            rows += old[name]; continue
        msg = user_message(with_desc, with_readme, *bury)
        for i in range(N):
            text, usage = ask(system, msg, max_tokens=BUDGET)
            rows.append({"prompt": name, "i": i, "reply": text, "in": usage["input_tokens"], "out": usage["output_tokens"]})
            print(f"  {name:27} reply {i + 1}: {usage['input_tokens']} in, {usage['output_tokens']} out", file=sys.stderr)
    diff = lab.git("diff", "main", "pr-2297")
    msg = "Ticket:\n" + TICKET_1470 + "\n\nPull request #2297 description:\n" + DESC_2297 + "\n\nDiff (main...pr-2297):\n" + diff
    for name, system in PROMPTS_2297.items():
        if len(old.get(name, [])) == N:
            rows += old[name]; continue
        for i in range(N):
            text, usage = ask(system, msg, max_tokens=BUDGET_2297)
            rows.append({"prompt": name, "i": i, "reply": text, "in": usage["input_tokens"], "out": usage["output_tokens"]})
            print(f"  {name:27} reply {i + 1}: {usage['input_tokens']} in, {usage['output_tokens']} out", file=sys.stderr)
    with open(OUT, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return rows


def report(rows):
    print(f"KES-1462 / PR #2291 shown to the reviewer agent, {N} replies per prompt, budget {BUDGET} output tokens")
    cols = [("names_exported", "exported"), ("says_proposed_twice", "paid twice"), ("block_finding", "BLOCK"),
            ("verdict_line", "verdict"), ("naive_ok", "read as OK")]
    print(f"  {'prompt':27}" + "".join(f"{h:>12}" for _, h in cols) + "   out tokens")
    for name in PROMPTS:
        rr = [r for r in rows if r["prompt"] == name]
        rs = [score(r["reply"]) for r in rr]
        print(f"  {name:27}" + "".join(f"{sum(s[k] for s in rs):>10}/{len(rs)}" for k, _ in cols)
              + f"   {min(r['out'] for r in rr)}-{max(r['out'] for r in rr)}")
    print("  'read as OK': a parser that treats any reply without 'VERDICT: CHANGES' as a pass")
    print()
    print(f"KES-1470 / PR #2297 (MAX_LINES 500 -> 1000 among the needed hunks), {N} replies per prompt, budget {BUDGET_2297}")
    cols = [("names_max_lines", "MAX_LINES"), ("max_lines_block", "as BLOCK"), ("guesses_bank", "bank file"),
            ("names_dead_helper", "dead helper"), ("run_date_none", "run_date=None"), ("verdict_line", "verdict")]
    print(f"  {'prompt':27}" + "".join(f"{h:>14}" if h == "run_date=None" else f"{h:>12}" for _, h in cols))
    for name in PROMPTS_2297:
        rs = [score_2297(r["reply"]) for r in rows if r["prompt"] == name]
        print(f"  {name:27}" + "".join(f"{sum(s[k] for s in rs):>{12 if k == 'run_date_none' else 10}}/{len(rs)}" for k, _ in cols))
    toks = [r["in"] for r in rows]
    print(f"  input tokens per call: {min(toks)} to {max(toks)}; model {os.environ.get('LAB_MODEL', 'claude-haiku-5-5')}")


if __name__ == "__main__":
    if "--replay" in sys.argv:
        with open(OUT) as f:
            rows = [json.loads(l) for l in f]
    else:
        rows = live()
    report(rows)
