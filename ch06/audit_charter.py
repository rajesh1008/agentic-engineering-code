"""Stale-instruction detector: checks every line of an instruction file against the repository it describes.
Stdlib only. Usage: python3 audit_charter.py <AGENTS.md> <repo_dir> [--json out.json]

Mechanical checks only. It finds lines that are falsifiable and false (paths, make targets, packages), lines that
repeat or contradict each other, lines aimed at another repository, and lines that no check could ever falsify.
It cannot tell you which true lines are worth their tokens; that judgement stays with a human.
"""
import json, os, re, sys, collections

TOPICS = {  # team-supplied lexicon: one topic, several ways of saying it. Two variants in one file = a conflict.
    "money arithmetic": ["kmoney", "money.quantize"],
    "fast test command": ["make quick", "make test-fast"],
    "formatter": ["black", "ruff"],
    "importer registry": ["importers/__init__.py", "importers/registry.py"],
}
VAGUE = re.compile(r"\b(be careful|try to|where possible|best practices?|good tests|clean|think about|make sure)\b", re.I)
STRUCT = re.compile(r"^- `[^`]+/` (contains|is where|holds)|^- The `[^`]+/` directory holds")
OTHER_REPO = re.compile(r"ledger-web|React|npm run|styled-components", re.I)
MARKER = re.compile(r"\*\*(IRON|GOLDEN|PREF|TRANSITIONAL)\.\*\*")

def tokens(s):
    return max(1, len(s) // 4)

def repo_facts(repo):
    paths = set()
    for d, _, fs in os.walk(repo):
        rel = os.path.relpath(d, repo)
        if rel != ".":
            paths.add(rel + "/")
        for f in fs:
            paths.add(os.path.normpath(os.path.join(rel, f)))
    targets = set(re.findall(r"^([\w-]+):", open(os.path.join(repo, "Makefile")).read(), re.M))
    pkgs = {re.split(r"[=<>]", l)[0].strip().lower().replace("-", "_")
            for l in open(os.path.join(repo, "requirements.txt")) if l.strip()}
    local = {p.split("/")[-1][:-3] for p in paths if p.endswith(".py")} | {"ledgerd", "money"}
    return paths, targets, pkgs, local

def audit(md, repo):
    paths, targets, pkgs, local = repo_facts(repo)
    lines = open(md).read().splitlines()
    findings = collections.defaultdict(list); rules = []; section = ""
    for n, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:]
        if not line.startswith("- "):
            continue
        rules.append((n, line))
        for tick in re.findall(r"`([^`]+)`", line):
            if "/" in tick or re.search(r"\.(py|md|txt|yml)$", tick):
                p = tick.rstrip("/") + ("/" if tick.endswith("/") else "")
                if p not in paths and not tick.startswith("ledger-web"):
                    findings["path that does not exist"].append((n, section, tick))
            m = re.match(r"make ([\w-]+)$", tick)
            if m and m.group(1) not in targets:
                findings["make target that does not exist"].append((n, section, tick))
            m = re.match(r"([a-z_]+)\.[A-Za-z_]+", tick)
            if m and "/" not in tick and not re.search(r"\.(py|md|txt|yml)$", tick):
                mod = m.group(1)
                if mod not in pkgs and mod not in local and (n, section, mod) not in findings["package not in requirements.txt"]:
                    findings["package not in requirements.txt"].append((n, section, mod))
        if re.match(r"- Use `(\w+)` to format", line) and "black" not in pkgs:
            findings["package not in requirements.txt"].append((n, section, "black"))
        if VAGUE.search(line):
            findings["unfalsifiable (no check could fail it)"].append((n, section, line[2:60]))
        if STRUCT.search(line):
            findings["describes what the code already shows"].append((n, section, line[2:60]))
        if OTHER_REPO.search(line):
            findings["belongs to another repository"].append((n, section, line[2:60]))
        if re.match(r"- (Note|Context) \(|- Context: in ", line):
            findings["history, not instruction"].append((n, section, line[2:60]))
    # aspirational: a checkable universal claim the repo does not satisfy
    imp = [p for p in paths if re.match(r"ledgerd/importers/(?!registry)\w+\.py$", p)]
    untested = [p for p in imp if f"tests/importers/test_{os.path.basename(p)}" not in paths]
    for n, line in rules:
        if "Every importer has a test" in line and untested:
            findings["aspirational (repo does not do this)"].append((n, "", f"{len(untested)} of {len(imp)} importers untested"))
    # duplicates and conflicts
    seen = collections.defaultdict(list)
    for n, line in rules:
        seen[line].append(n)
    for line, ns in seen.items():
        if len(ns) > 1:
            findings["exact duplicate"].append((ns[0], "", f"lines {', '.join(map(str, ns))}: {line[2:50]}"))
    for topic, variants in TOPICS.items():
        hits = {v: [n for n, l in rules if v in l] for v in variants}
        used = {v: ns for v, ns in hits.items() if ns}
        if len(used) > 1:
            findings["conflict (same topic, different answers)"].append(
                (min(min(ns) for ns in used.values()), topic, "; ".join(f"{v} @ {ns}" for v, ns in used.items())))
    marked = sum(1 for _, l in rules if MARKER.search(l))
    return lines, rules, findings, marked

def main(argv):
    md, repo = argv[0], argv[1]
    lines, rules, f, marked = audit(md, repo)
    text = "\n".join(lines)
    flagged = {n for items in f.values() for n, *_ in items}
    print(f"Audit of {md} against {repo}")
    print(f"  {len(lines)} lines, {len(text.split()):,} words, ~{tokens(text):,} tokens on every turn")
    print(f"  {len(rules)} bullet lines; {marked} carry a strength marker (IRON/GOLDEN/PREF)")
    for cat in ["path that does not exist", "make target that does not exist", "package not in requirements.txt",
                "conflict (same topic, different answers)", "aspirational (repo does not do this)", "exact duplicate",
                "belongs to another repository", "describes what the code already shows",
                "unfalsifiable (no check could fail it)", "history, not instruction"]:
        items = f.get(cat, [])
        print(f"  {cat:<42}{len(items):>4}")
        for n, sec, what in items[:3] if cat not in ("history, not instruction", "unfalsifiable (no check could fail it)") else items[:1]:
            print(f"      line {n:<4}{('[' + sec + '] ') if sec else ''}{what}")
    clean = [n for n, _ in rules if n not in flagged]
    dup_lines = {int(x) for _, _, w in f.get("exact duplicate", []) for x in w.split(":")[0][6:].split(", ")}
    other = {n for c, items in f.items() if c != "exact duplicate" for n, *_ in items}
    survivors = {l for n, l in rules if n not in other}
    print(f"  Bullet lines with no finding: {len(clean)} of {len(rules)}; distinct true instructions once "
          f"duplicates are merged: {len(survivors)}")
    if "--json" in argv:
        json.dump({k: v for k, v in f.items()}, open(argv[argv.index("--json") + 1], "w"), indent=1)

if __name__ == "__main__":
    main(sys.argv[1:])
