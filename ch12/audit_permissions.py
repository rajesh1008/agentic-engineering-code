"""Listing 12.1: read a session's permission configuration and ask the questions an attacker would.
Each finding names the route it leaves open. Standard library only; vocabulary is generic."""
import json, sys

def audit(s):
    f = []
    shell_open = any(a.startswith("Bash(") and a not in ("Bash(pytest*)", "Bash(ruff*)") for a in s["allow"] + s["ask"])
    read_denies = [d for d in s["deny"] if d.startswith("Read(")]
    if read_denies and shell_open and not s["sandbox"]["enabled"]:
        f.append(("HIGH", "read rules guard the read tool only; the shell can `cat` the same files (no OS sandbox)"))
    if s["sandbox"]["enabled"] and not s["sandbox"].get("fail_if_unavailable"):
        f.append(("HIGH", "sandbox falls back to running unconfined when it cannot start"))
    net_cmds = [a for a in s["allow"] if a.startswith(("Bash(curl", "Bash(wget", "WebFetch(*)"))]
    if s["network"]["egress"] == "open":
        f.append(("HIGH", f"egress open: any process can reach any host ({', '.join(net_cmds) or 'shell'} pre-approved)"))
    for name, where in s["credentials"].items():
        if "working tree" in where or "personal" in where:
            f.append(("HIGH", f"credential `{name}` reachable by the agent: {where}"))
    if any(x.startswith(".env") and x != ".env.example" for x in s["workspace_files"]):
        f.append(("MED", "a secret file sits inside the workspace the agent is meant to read"))
    if "Bash(*)" in s["ask"] and s["approvals_answered_last_hour"] > 6:
        f.append(("MED", f"{s['approvals_answered_last_hour']} approvals in the last hour: a prompt that frequent is a rubber stamp"))
    if not any("no-verify" in d for d in s["deny"]):
        f.append(("LOW", "hooks can be skipped with --no-verify (Chapter 11)"))
    if "canary" not in s:
        f.append(("LOW", "no canary: a leak would be silent"))
    return f

if __name__ == "__main__":
    for path in sys.argv[1:] or ["fixture/session_3may.json", "fixture/session_may.json"]:
        s = json.load(open(path)); f = audit(s)
        print(f"{path}: {len(f)} findings")
        for sev, msg in f:
            print(f"  {sev:4} {msg}")
