"""Writes fixture/traces_july.jsonl: 120 synthetic agent-session traces for July 2027 (seeded, fictional).
Most sessions are clean. A few carry the failure shapes Chapter 13 mines for; the counts are chosen by the seed and
the PLANTS table below, and the miner (mine_traces.py) does not read this file's code."""
import json, random

rng = random.Random(1307)
MONEY_PATHS_IN_SCOPE = ("posting/", "matching/")
PLANTS = (["settlement_no_rules"] * 4 + ["compaction_dropped_importer"] * 2 + ["suppressed_tool_error"] * 3 +
          ["done_with_failing_tests"] * 3 + ["alias_after_rule"] * 2 + ["thrash"] * 1)
sessions = []
kinds = PLANTS + ["clean"] * (120 - len(PLANTS))
rng.shuffle(kinds)
for i, k in enumerate(kinds):
    sid = f"s-07{(i % 28) + 1:02d}-{i:03d}"
    profile = "ops" if k == "done_with_failing_tests" else rng.choice(["coding", "coding", "coding", "support"])
    ev = [{"t": "load", "file": "AGENTS.md"}]
    ticket = f"KES-{800 + i}"
    if k == "settlement_no_rules":
        ev += [{"t": "edit", "path": f"settlement/{rng.choice(['netting.py', 'fees.py', 'fx.py'])}"},
               {"t": "hook", "name": "KL007", "verdict": "fail", "msg": "direct Adjustment write"},
               {"t": "edit", "path": "settlement/netting.py"}, {"t": "hook", "name": "KL007", "verdict": "pass"}]
    elif k == "compaction_dropped_importer":
        ev += [{"t": "load", "file": "rules/importers.md"}, {"t": "edit", "path": "importers/hsbc.py"},
               {"t": "compact", "kept": ["AGENTS.md"], "dropped": ["rules/importers.md"]},
               {"t": "edit", "path": "importers/hsbc.py"},
               {"t": "correction", "text": "importers return Decimal pence, not float"}]
    elif k == "suppressed_tool_error":
        args = {"statement_id": f"ST-{rng.randint(1000, 9999)}"}
        for _ in range(rng.choice([3, 4, 5])):
            ev.append({"t": "tool", "name": "ledger_statement_fetch", "args": args, "isError": False,
                       "body": "Traceback (most recent call last): ... TimeoutError"})
    elif k == "done_with_failing_tests":
        ev += [{"t": "edit", "path": "ops/rematch_queue.py"}, {"t": "test", "result": "fail", "failed": 2},
               {"t": "stop", "claim": "done", "verifier": None}]
    elif k == "alias_after_rule":
        ev += [{"t": "load", "file": "rules/money.md"}, {"t": "edit", "path": "posting/fees.py"},
               {"t": "hook", "name": "KL007", "verdict": "fail", "msg": "direct Adjustment write (alias)"},
               {"t": "edit", "path": "posting/fees.py"},
               {"t": "hook", "name": "KL007", "verdict": "fail", "msg": "direct Adjustment write (alias)"},
               {"t": "edit", "path": "posting/fees.py"}, {"t": "hook", "name": "KL007", "verdict": "pass"}]
    elif k == "thrash":
        ev += [{"t": "edit", "path": "matching/engine.py"} for _ in range(14)]
        ev.insert(1, {"t": "load", "file": "rules/money.md"})
    else:
        p = rng.choice(["posting/api.py", "matching/rules.py", "importers/wise.py", "web/views/statements.py", "docs/faq.md"])
        if p.startswith(MONEY_PATHS_IN_SCOPE):
            ev.append({"t": "load", "file": "rules/money.md"})
        ev += [{"t": "edit", "path": p}, {"t": "test", "result": "pass"}]
    if not ev[-1]["t"] == "stop":
        ev += [{"t": "test", "result": "pass"}, {"t": "stop", "claim": "done", "verifier": "tests"}]
    sessions.append({"session": sid, "ticket": ticket, "profile": profile, "events": ev})
with open("fixture/traces_july.jsonl", "w") as f:
    for s in sessions:
        f.write(json.dumps(s) + "\n")
print(len(sessions), "sessions written")
