"""Token accounting for an agent trajectory, by tier, with Osmani's context-rot tells. Stdlib only.

Usage: python3 token_ledger.py tom_session.jsonl
Tiers: fixed (system prompt, instruction file, tool descriptions), conversation (user + assistant), tool outputs.
"""
import json, sys, fnmatch
from collections import Counter

PROTECTED = ["*/migrations/00[0-3][0-9]_*.py"]      # applied migrations: never edit, add a new one
ZONES = [(0.40, "ok"), (0.60, "caution: wrap up the phase"), (1.01, "over 60%: reset, do not push on")]

def zone(u):
    return next(label for limit, label in ZONES if u < limit)

def ledger(rows):
    fixed = sum(rows[0]["parts"].values()); window = rows[0]["window"]
    convo, tools, history = 0, 0, []          # history: (turn, tier, tokens) since the last compaction
    snapshots, tells, last_sigs, crossed, clock = [], [], [], set(), "09:40"
    for r in rows[1:]:
        k = r["kind"]; clock = r.get("time", clock)
        if k in ("user", "assistant"):
            convo += r["tokens"]; history.append((r["turn"], "convo", r["tokens"]))
        elif k == "tool":
            tools += r["tokens"]; history.append((r["turn"], "tool", r["tokens"]))
            last_sigs = (last_sigs + [r["sig"]])[-3:]
            if len(last_sigs) == 3 and len(set(last_sigs)) == 1:
                tells.append((r["turn"], "same tool call, same result, 3 turns running"))
        elif k == "compact":
            cut = r["turn"] - r["keep_last"]
            old = [h for h in history if h[0] <= cut]
            convo -= sum(h[2] for h in old if h[1] == "convo"); tools -= sum(h[2] for h in old if h[1] == "tool")
            history = [h for h in history if h[0] > cut] + [(r["turn"], "convo", r["summary_tokens"])]
            convo += r["summary_tokens"]
            tells.append((r["turn"], f"compaction: {len(old)} items -> {r['summary_tokens']:,}-token summary"))
        elif k == "edit" and any(fnmatch.fnmatch(r["path"], p) for p in PROTECTED):
            tells.append((r["turn"], f"rule broken: edited applied migration {r['path'].split('/')[-1]}"))
        elif k == "assistant_text" and "absolutely right" in r["text"]:
            tells.append((r["turn"], "reflexive agreement: \"You're absolutely right\""))
        total = fixed + convo + tools; u = total / window
        for limit in (0.40, 0.60):
            if u >= limit and limit not in crossed:
                crossed.add(limit); tells.append((r["turn"], f"crossed {limit:.0%} of window at {clock}"))
        if k == "compact":
            snapshots.append((r["turn"], clock + "*", convo, tools, total, u))
        if k == "tool" and (r["turn"] % 30 == 0 or r["turn"] in (152, 171, 212)):
            snapshots.append((r["turn"], clock, convo, tools, total, u))
    return fixed, window, snapshots, sorted(tells)

def main(path):
    rows = [json.loads(l) for l in open(path)]
    fixed, window, snaps, tells = ledger(rows)
    print(f"Fixed load before the first user token: {fixed:,} tokens ({fixed / window:.1%} of {window:,})")
    for name, n in rows[0]["parts"].items():
        print(f"   {name:<28}{n:>7,}")
    print(f"\n{'turn':>4} {'clock':>6} {'convo':>8} {'tools':>8} {'total':>9} {'used':>6}  zone")
    for t, clk, c, to, tot, u in snaps:
        print(f"{t:>4} {clk:>6} {c:>8,} {to:>8,} {tot:>9,} {u:>6.0%}  {zone(u)}")
    print("   (* = straight after compaction)")
    tools_seen = Counter(r["tool"] for r in rows if r["kind"] == "tool")
    tool_tokens = sum(r["tokens"] for r in rows if r["kind"] == "tool")
    print(f"\nTool output produced over the session: {tool_tokens:,} tokens; top producers:")
    by_tool = Counter()
    for r in rows:
        if r["kind"] == "tool":
            by_tool[r["tool"]] += r["tokens"]
    for name, n in by_tool.most_common(3):
        print(f"   {name:<26}{n:>8,}  ({tools_seen[name]} calls)")
    print("\nTells and events:")
    i = 0
    while i < len(tells):
        j = i
        while j + 1 < len(tells) and tells[j + 1][1] == tells[i][1] and tells[j + 1][0] == tells[j][0] + 1:
            j += 1
        span = f"{tells[i][0]}" if i == j else f"{tells[i][0]}-{tells[j][0]}"
        print(f"   turn {span:>7}  {tells[i][1]}")
        i = j + 1
    json.dump({"snapshots": snaps, "fixed": fixed, "window": window, "series": series(rows)}, open("ledger_out.json", "w"))

def series(rows):
    """Per-turn tier totals, for the figure."""
    out, fixed, convo, tools, hist = [], sum(rows[0]["parts"].values()), 0, 0, []
    for r in rows[1:]:
        if r["kind"] in ("user", "assistant"):
            convo += r["tokens"]; hist.append((r["turn"], 0, r["tokens"]))
        elif r["kind"] == "tool":
            tools += r["tokens"]; hist.append((r["turn"], 1, r["tokens"]))
            out.append((r["turn"], fixed, convo, tools))
        elif r["kind"] == "compact":
            cut = r["turn"] - r["keep_last"]
            convo = sum(h[2] for h in hist if h[0] > cut and h[1] == 0) + r["summary_tokens"]
            tools = sum(h[2] for h in hist if h[0] > cut and h[1] == 1)
            hist = [h for h in hist if h[0] > cut] + [(r["turn"], 0, r["summary_tokens"])]
    return out

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tom_session.jsonl")
