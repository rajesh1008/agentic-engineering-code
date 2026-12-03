"""Listing 13.3: mine a month of session traces for failures nobody reported, classify each one (context,
constraint, verification, planning), assign the repair to the harness or the model, and batch rule-of-three
candidates into the flywheel inbox.  usage: python3 mine_traces.py [fixture/traces_july.jsonl]"""
import json, sys, os, collections

DECLARED_MONEY_PATHS = ("posting/", "matching/", "settlement/")      # kestrel-charter required declaration
RULE_SCOPES = {"rules/money.md": ("posting/", "matching/"), "rules/importers.md": ("importers/",)}


def classify(s):
    """Yield (class, owner, signature, evidence) for each failure in one session trace."""
    ctx, last_test, run, reported = {"AGENTS.md"}, None, [], False
    edits = collections.Counter()
    hook_fails = collections.Counter()
    for e in s["events"]:
        t = e["t"]
        if t == "load":
            ctx.add(e["file"])
        elif t == "compact":
            for f in e["dropped"]:
                ctx.discard(f)
                for p in RULE_SCOPES.get(f, ()):
                    ctx.add(f"__dropped__{p}")
        elif t == "edit":
            edits[e["path"]] += 1
            if e["path"].startswith(DECLARED_MONEY_PATHS) and "rules/money.md" not in ctx and not reported:
                top = e["path"].split("/")[0] + "/"
                yield ("context", "harness", f"rules/money.md not loaded for {top}",
                       f"{e['path']} is a declared money path; the rule's scope is {RULE_SCOPES['rules/money.md']}")
                reported = True                      # one report per session
            for marker in [m for m in ctx if m.startswith("__dropped__")]:
                if e["path"].startswith(marker[11:]):
                    yield ("context", "harness", f"compaction dropped the rule for {marker[11:]}",
                           f"edit to {e['path']} after compaction removed its rule file")
                    ctx.discard(marker)
        elif t == "hook" and e["verdict"] == "fail":
            hook_fails[(e["name"], e["msg"])] += 1
            if hook_fails[(e["name"], e["msg"])] == 2 and "rules/money.md" in ctx:
                yield ("constraint", "model", f"{e['name']} fired twice with the rule in context",
                       "the model received the rule and the hook message and repeated the write")
        elif t == "tool":
            run = run + [e] if run and run[-1]["name"] == e["name"] and run[-1]["args"] == e["args"] else [e]
            if len(run) == 3:
                if not e["isError"] and "Traceback" in e["body"]:
                    yield ("planning", "harness", f"{e['name']} returns errors as success (isError false)",
                           "same call repeated 3+ times; the model never saw an error flag")
                else:
                    yield ("planning", "harness", f"no loop breaker on repeated {e['name']}",
                           "same call and arguments 3 times running")
        elif t == "test":
            last_test = e["result"]
        elif t == "stop" and e["claim"] == "done" and last_test == "fail":
            owner = "harness" if not e.get("verifier") else "model"
            yield ("verification", owner, f"'done' accepted with failing tests (profile {s['profile']}, no verifier)",
                   "stop hook did not run the tests before accepting the claim")
    for path, n in edits.items():
        if n >= 10:
            yield ("planning", "unassigned", f"thrash: {n} edits to {path}", "needs a person to read the run")


def main(path):
    sessions = [json.loads(l) for l in open(path)]
    found = [(s["session"], *f) for s in sessions for f in classify(s)]
    print(f"{len(sessions)} sessions, {len(found)} failures found, {len({f[0] for f in found})} sessions affected")
    by_class = collections.Counter((f[1], f[2]) for f in found)
    for (cls, owner), n in sorted(by_class.items()):
        print(f"  {cls:13} owner={owner:10} {n}")
    groups = collections.defaultdict(list)
    for sid, cls, owner, sig, ev in found:
        groups[(cls, owner, sig)].append(sid)
    os.makedirs("inbox", exist_ok=True)
    print("signatures:")
    for (cls, owner, sig), sids in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        n = len(sids)
        if owner == "model":
            action = "no patch: model; DB grant already enforces"
        elif owner == "unassigned":
            action = "read the run"
        else:
            action = "CANDIDATE -> inbox" if n >= 3 else ("watch (2)" if n == 2 else "noise (1)")
        print(f"  {n}x {cls:12} {sig}  [{action}]")
        if action.startswith("CANDIDATE"):
            name = "inbox/2027-07-30-" + "".join(ch if ch.isalnum() else "-" for ch in sig.lower())[:48].strip("-") + ".md"
            with open(name, "w") as f:
                f.write(f"# Candidate: {sig}\n\nClass: {cls}. Owner: {owner}.\nEvidence: {', '.join(sids)}\n"
                        f"Source: trace mining, July 2027\nProposed patch: (curator writes; one structural change)\n")
            print(f"      wrote {name}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fixture/traces_july.jsonl")
