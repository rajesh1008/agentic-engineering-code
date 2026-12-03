"""Write tom_session.jsonl: a synthetic 212-turn agent session shaped like the one in Chapter 5's opening scene.

Nothing here was recorded from a real model. Sizes and events are chosen to be typical of a long migration session
on a Django monolith, then fixed with a seed so every reader gets the same file.  Run: python3 make_trajectory.py
"""
import json, random

WINDOW = 200_000
FIXED = {  # loaded before the first user token, every turn
    "system prompt (vendor)": 3_100,
    "AGENTS.md (540 lines)": 7_400,
    "mcp: tracker (14 tools)": 3_800,
    "mcp: wiki (22 tools)": 5_200,
    "mcp: db-explorer (31 tools)": 6_100,
    "mcp: browser (19 tools)": 4_900,
}
TOOLS = {  # tool -> (min, max) output tokens, after the vendor's own truncation of very long outputs
    "grep": (80, 500), "read_file": (300, 1_500), "edit_file": (60, 200),
    "pytest -q tests/posting": (150, 900), "pytest matching/": (1_600, 3_400),
    "git diff": (200, 1_200), "mcp.wiki.search": (700, 1_800), "mcp.db.describe": (400, 1_100),
}
APPLIED = "ledgerd/posting/migrations/0031_vat_rounding.py"

def main(seed=5):
    rnd = random.Random(seed)
    rows = [{"turn": 0, "kind": "fixed", "parts": FIXED, "window": WINDOW},
            {"turn": 0, "kind": "user", "tokens": 180, "text": "Move posting/ and matching/ off the Django 3.2 "
             "deprecations (ugettext, url(), force_text, NullBooleanField). Keep the money rules. Run tests as you go."}]
    minute, live = 0.0, [0]          # live: tokens per turn since the last compaction (to place auto-compaction)
    fixed = sum(FIXED.values())
    for t in range(1, 213):
        minute += rnd.uniform(1.2, 2.6)
        stamp = f"{9 + int((40 + minute) // 60):02d}:{int((40 + minute) % 60):02d}"
        a = rnd.randint(120, 420)
        rows.append({"turn": t, "kind": "assistant", "time": stamp, "tokens": a})
        if 148 <= t <= 152:   # stuck: same failing test, same command, same result
            tool, sig = "pytest matching/", "FAILED test_rematch_tolerance (1 failed)"
        else:
            tool = rnd.choices(list(TOOLS), weights=[18, 22, 16, 9, 6, 8, 4, 3])[0]
            sig = f"{tool}#{t}"
        lo, hi = TOOLS[tool]
        out = rnd.randint(lo, hi)
        rows.append({"turn": t, "kind": "tool", "tool": tool, "tokens": out, "sig": sig})
        live.append(a + out)
        if fixed + 180 + sum(live) >= 0.90 * WINDOW:      # the vendor harness compacts at 90%
            rows.append({"turn": t, "kind": "compact", "keep_last": 10, "summary_tokens": 5_800,
                         "note": "vendor auto-compaction at 90% of window"})
            live = [5_800] + live[-10:]
        if t == 171:
            rows.append({"turn": t, "kind": "edit", "path": APPLIED})
        if t in (178, 190, 204):
            rows.append({"turn": t, "kind": "assistant_text", "text": "You're absolutely right, I should not have "
                         "changed that file. Let me fix it."})
        if t in (60, 120):  # Tom's mid-session corrections, typed into the chat
            rows.append({"turn": t, "kind": "user", "tokens": 90,
                         "text": "Reminder: amounts are Decimal, never float; don't touch applied migrations."})
    with open("tom_session.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"wrote tom_session.jsonl: {len(rows)} events, 212 turns")

if __name__ == "__main__":
    main()
