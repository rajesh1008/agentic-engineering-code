"""Map a harness from the files that carry it (Listing 9.1).

Walks one or more repository roots, recognises the artefacts that steer or check an agent, and classifies each by
  kind   Ford's four: guide (describes, before) | guard (rules, before) | check (judges, after) | sensor (shows, after)
  layer  Johnson's charter layers: personal | repo | policy, plus the contracts row (how a unit of work is specified)
  lever  Johnson's levers: input (what reaches the agent) | output (what is let through) | recovery (the next move
         after a failure)
  when   session | pre-commit | CI | weekly | review       mode  computational (code decides) | inferential (a model
         or a person reads and decides)
Then prints the inventory, the layer-by-lever grid, and the gaps. usage: python3 harness_map.py [fixture]
"""
import json, os, re, sys
from collections import Counter, defaultdict

LAYERS = ["personal", "repo", "policy", "contracts"]
LEVERS = ["input", "output", "recovery"]

def art(name, kind, layer, lever, when, mode, src, note=""):
    return dict(name=name, kind=kind, layer=layer, lever=lever, when=when, mode=mode, src=src, note=note)

def read(p):
    with open(p) as f:
        return f.read()

# ------------------------------------------------------------------ recognisers: (path regex, function) -> artefacts
def r_agents(p, rel, layer):
    return [art("AGENTS.md (root map)", "guide", layer, "input", "session", "inferential", rel)]

def r_local(p, rel, layer):
    return [art(f"{rel.split('/')[1]}: AGENTS.local.md", "guide", "personal", "input", "session", "inferential", rel)]

def r_glossary(p, rel, layer):
    return [art("glossary.md", "guide", layer, "input", "session", "inferential", rel)]

def r_rules(p, rel, layer):
    out = []
    for line in read(p).splitlines():
        m = re.match(r"(IRON|GOLDEN|PREF): (.*?)(?:\s+enforced-by: (\S+))?$", line)
        if m:
            tier, text, enf = m.groups()
            out.append(art(f"{os.path.basename(rel)} {tier}: {text[:46]}", "guard", layer, "input", "session",
                           "inferential", rel, note=f"enforced-by={enf}" if enf else ("UNENFORCED" if tier == "IRON" else "")))
    return out

def r_skill(p, rel, layer):
    name = rel.split("/")[-2]
    lever = "recovery" if name in ("session-handoff", "investigate-rematch") else "input"
    return [art(f"skill {name}", "guide", layer, lever, "on request", "inferential", rel)]

def r_adr(p, rel, layer):
    return [art(os.path.basename(rel)[:-3], "guide", layer, "input", "on request", "inferential", rel)]

def r_pr_template(p, rel, layer):
    return [art("PR evidence template (5 fields)", "check", "contracts", "output", "review", "inferential", rel)]

def r_feature_list(p, rel, layer):
    return [art(f"{rel.split('/')[-2]} feature_list.json", "check", "contracts", "input", "session", "computational", rel,
                note="only the harness flips passes")]

def r_progress(p, rel, layer):
    return [art(f"{rel.split('/')[-2]} PROGRESS.md", "guide", "contracts", "recovery", "session", "inferential", rel)]

def r_precommit(p, rel, layer):
    out = []
    for hid, cmt in re.findall(r"- id: (\S+)\s*(?:#\s*(.*))?", read(p)):
        kind = "guard" if hid == "migrations-applied" else "check"
        out.append(art(f"pre-commit {hid}", kind, layer, "output", "pre-commit", "computational", rel, note=cmt.strip()))
    return out

def r_ci(p, rel, layer):
    out = []
    for job, run, cmt in re.findall(r"^\s+([\w-]+):\s+\{run: \"(.*?)\"\}\s*(?:#\s*(.*))?$", read(p), re.M):
        out.append(art(f"CI {job}", "check", layer, "output", "CI", "computational", rel, note=(cmt or run)[:60]))
    return out

def r_settings(p, rel, layer):
    s = json.loads(read(p)); out = []
    if layer == "personal":
        if s.get("defaultMode") == "bypassPermissions":
            out.append(art(f"{rel.split('/')[1]}: defaultMode=bypassPermissions", "guard", "personal", "output", "session",
                           "computational", rel, note="LOOSENS"))
        return out
    perms = s.get("permissions", {})
    for d in perms.get("deny", []):
        out.append(art(f"deny {d}", "guard", layer, "output", "session", "computational", rel))
    for a in perms.get("ask", []):
        out.append(art(f"ask {a}", "guard", layer, "output", "session", "computational", rel))
    hook_kind = {"reconcile_diff": ("sensor", "output"), "bearings": ("guide", "input"), "compile_skill": ("check", "input"),
                 "reassert_money_rules": ("guide", "input"), "check_handoff": ("check", "recovery")}
    for event, cmds in s.get("hooks", {}).items():
        for c in cmds:
            stem = os.path.basename([w for w in c.split() if w.endswith(".py")][0])[:-3]
            k, lv = hook_kind.get(stem, ("check", "output"))
            out.append(art(f"hook {event}: {stem}", k, layer, lv, "session", "computational", rel))
    if layer == "policy" and s.get("disableBypassPermissionsMode"):
        out.append(art("managed setting: bypass mode disabled", "guard", "policy", "output", "session", "computational", rel))
    if "compaction_threshold" in s:
        out.append(art(f"compaction at {int(100 * s['compaction_threshold'])}%", "guard", layer, "input", "session",
                       "computational", rel))
    return out

def r_mcp(p, rel, layer):
    return [art("MCP config (trimmed tracker, 2-tool db explorer)", "guard", layer, "input", "session", "computational", rel)]

def r_ops(p, rel, layer):
    name = os.path.basename(rel)
    return [art(name, "sensor", layer, "recovery", "weekly" if "weekly" in name else "monthly", "inferential", rel)]

def r_company(p, rel, layer):
    out = []
    for line in read(p).splitlines():
        m = re.match(r"(LOCKED )?(\d): (.*)", line)
        if m:
            kind = "guard"
            out.append(art(f"company rule {m.group(2)}{' (locked)' if m.group(1) else ''}: {m.group(3)[:40]}", kind,
                           "policy", {"5": "output", "6": "recovery"}.get(m.group(2), "input"), "session", "inferential", rel))
    return out

def r_profile(p, rel, layer):
    txt = read(p); name = os.path.basename(rel)[:-5]
    out = [art(f"tool profile {name}", "guard", "policy", "input", "session", "computational", rel)]
    if "approval: person" in txt:
        out.append(art(f"profile {name}: person approves applies", "guard", "policy", "output", "session", "inferential", rel))
    return out

def r_policy_misc(p, rel, layer):
    n = os.path.basename(rel)
    table = {"pins.yaml": ("gateway pins + definition snapshots", "guard", "input", "computational"),
             "tool-safety-matrix.csv": ("tool-safety matrix", "guard", "output", "inferential"),
             "branch-protection.yaml": ("branch protection (required checks, 2 approvals on money paths)", "check",
                                        "output", "computational")}
    name, kind, lever, mode = table[n]
    return [art(name, kind, "policy", lever, "CI" if kind == "check" else "session", mode, rel)]

RECOGNISERS = [
    (r"/AGENTS\.md$", r_agents), (r"AGENTS\.local\.md$", r_local), (r"/glossary\.md$", r_glossary),
    (r"/rules/[\w-]+\.md$", r_rules), (r"/skills/[\w-]+/SKILL\.md$", r_skill), (r"/docs/adr/", r_adr),
    (r"pull_request_template\.md$", r_pr_template), (r"/work/KES-\d+/feature_list\.json$", r_feature_list),
    (r"/work/KES-\d+/PROGRESS\.md$", r_progress), (r"\.pre-commit-config\.yaml$", r_precommit),
    (r"/workflows/[\w-]+\.yml$", r_ci), (r"\.agent/settings\.json$", r_settings), (r"\.agent/mcp\.json$", r_mcp),
    (r"managed-settings\.json$", r_settings), (r"/ops/", r_ops), (r"(company-rules|incident-rule)\.md$", r_company), (r"/profiles/[\w-]+\.yaml$", r_profile),
    (r"(pins\.yaml|tool-safety-matrix\.csv|branch-protection\.yaml)$", r_policy_misc),
]

def layer_of(rel):
    if rel.startswith("home/"): return "personal"
    if rel.startswith("kestrel-charter/"): return "policy"
    return "repo"

def scan(root):
    arts = []
    for d, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            p = os.path.join(d, f); rel = os.path.relpath(p, root)
            for rx, fn in RECOGNISERS:
                if re.search(rx, "/" + rel):
                    arts += fn(p, rel, layer_of(rel)); break
    return arts

def exists_enforcer(root, enf):
    kind, name = enf.split(":", 1)
    if kind == "test": return os.path.exists(f"{root}/ledgerd/tests/{name}.py")
    if kind == "lint": return os.path.exists(f"{root}/ledgerd/tools/lint_{name.replace('-', '_')}.py")
    if kind == "hook": return f"id: {name}" in read(f"{root}/ledgerd/.pre-commit-config.yaml")
    return False

def findings(root, arts):
    out = []
    grid = {(a["layer"], a["lever"]) for a in arts if a["note"] != "LOOSENS"}
    for L in LAYERS:
        for V in LEVERS:
            if (L, V) not in grid:
                out.append(f"empty cell: {L} x {V}")
    for a in arts:
        if a["note"] == "UNENFORCED":
            out.append(f"IRON rule enforced only by prose: {a['name']}")
        if a["note"].startswith("enforced-by=") and not exists_enforcer(root, a["note"][12:]):
            out.append(f"rule names an enforcer that does not exist: {a['name']}")
        if a["note"] == "LOOSENS" and not any(b["name"].startswith("managed setting: bypass") for b in arts):
            out.append(f"personal layer loosens a repo guard: {a['name']} (repo settings do not forbid it)")
    pre = read(f"{root}/ledgerd/.pre-commit-config.yaml"); ci = read(f"{root}/ledgerd/.github/workflows/ci.yml")
    for lint in re.findall(r"tools/(lint_\w+)\.py", ci):
        if lint[5:].replace("_", "-") not in pre:
            out.append(f"fast check runs only in CI (feedback after commit): {lint}")
    in_session = [a for a in arts if a["kind"] == "sensor" and a["when"] == "session"]
    if not in_session:
        out.append("no sensor reaches the agent during a session (every sensor is read by a person, weekly or monthly)")
    return out

def main(root):
    arts = scan(root)
    kinds = Counter(a["kind"] for a in arts)
    comp = sum(a["mode"] == "computational" for a in arts)
    print(f"{len(arts)} controls found in {os.path.basename(os.path.normpath(root))}/  " + "  ".join(f"{k} {kinds[k]}" for k in ("guide", "guard", "check", "sensor"))
          + f"  | computational {comp}, inferential {len(arts) - comp}")
    print("\nlayer-by-lever grid (count, then kinds present)")
    cell = defaultdict(list)
    for a in arts:
        if a["note"] != "LOOSENS":
            cell[(a["layer"], a["lever"])].append(a)
    print(f"{'':11}" + "".join(f"{v:<27}" for v in LEVERS))
    for L in LAYERS:
        row = f"{L:<11}"
        for V in LEVERS:
            c = cell[(L, V)]
            ks = "/".join(sorted({x['kind'] for x in c}))
            row += f"{(str(len(c)) + ' ' + ks) if c else '-- empty --':<27}"
        print(row)
    print("\nwhen the control runs")
    print("  " + "  ".join(f"{w} {n}" for w, n in Counter(a["when"] for a in arts).most_common()))
    print("\nfindings")
    for i, f in enumerate(findings(root, arts), 1):
        print(f"  {i:>2}. {f}")
    json.dump(arts, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_out.json"), "w"), indent=1)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture"))
