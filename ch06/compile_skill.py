"""Context-scoped skill compilation with a resolved cascade view and verification. Stdlib only.

Usage: python3 compile_skill.py "<task>" --touch PATH [PATH ...] [--budget N]

1. Resolve the cascade for the touched paths: company charter -> project rule files -> personal AGENTS.local.md,
   innermost wins unless an outer rule is locked. Print the resolved view with each rule's layer of origin.
2. Route the task to a skill (same router as skill_loader.py, with the rewritten descriptions).
3. Compile one bundle: root AGENTS.md + resolved IRON/GOLDEN rules for these paths + glossary entries for terms the
   task or skill uses + the skill body + only the references it needs. PREF rules are left to linters and hooks.
4. Verify the bundle before the agent sees it: required declarations, locks, cross-layer drift, paths and make
   targets that do not exist, glossary not-list words, and the token budget.
"""
import os, re, sys, json, glob, fnmatch, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skill_loader as SL

HERE = os.path.dirname(os.path.abspath(__file__)); C = f"{HERE}/charter_dec"; REPO = f"{HERE}/kestrel_repo"
LAYERS = [("company", [f"{C}/company/AGENTS.md"]), ("project", sorted(glob.glob(f"{C}/ledgerd/rules/*.md"))),
          ("local", [f"{C}/ledgerd/AGENTS.local.md"])]          # outermost first
tokens = SL.tokens

def parse(path, layer):
    out = []
    for block in re.split(r"\n\s*\n", open(path).read()):
        m = re.search(r"\*\*(IRON|GOLDEN|PREF)\.\*\* (.*)", block)
        meta = re.search(r"<!-- topic=(\S+) paths=(\S+) lock=(\S*) -->", block)
        if m and meta:
            out.append(dict(layer=layer, src=os.path.relpath(path, C), tier=m.group(1), text=m.group(2),
                            topic=meta.group(1), paths=meta.group(2).split(","), lock=meta.group(3), block=block))
    return out

def applies(rule, touched):
    return any(fnmatch.fnmatch(t, g) or g == "**" for t in touched for g in rule["paths"])

def resolve(touched):
    rules = [r for layer, files in LAYERS for f in files for r in parse(f, layer)]
    live = [r for r in rules if applies(r, touched)]
    by_topic, notes = {}, []
    for r in live:                                       # outermost first, so later (inner) rules displace
        cur = by_topic.get(r["topic"])
        if cur and cur["lock"]:
            notes.append(f"LOCK HELD  {r['topic']}: {r['src']} ({r['layer']}) tried to override "
                         f"{cur['src']} (lock={cur['lock']}); kept the locked rule")
            continue
        if cur and cur["text"] != r["text"]:
            ratio = difflib.SequenceMatcher(None, cur["text"], r["text"]).ratio()
            kind = "DRIFT     " if "copied from" in r["block"] or ratio > 0.7 else "REFINES   "
            notes.append(f"{kind} {r['topic']}: {r['src']} displaces {cur['src']} (similarity {ratio:.2f})")
        by_topic[r["topic"]] = r
    return list(by_topic.values()), notes

def glossary():
    entries = {}
    for block in open(f"{C}/ledgerd/glossary.md").read().split("## ")[1:]:
        term = block.splitlines()[0].strip()
        nots = re.search(r"^Not: (.*)$", block, re.M).group(1)
        banned = [w.strip() for w in re.sub(r"\([^)]*\)", "", nots).replace(";", ",").split(",") if w.strip()]
        entries[term] = dict(text="## " + block.strip(), banned=banned)
    return entries

def main(argv):
    task = argv[0]; touched = []; budget = 6000
    if "--touch" in argv:
        touched = [a for a in argv[argv.index("--touch") + 1:] if not a.startswith("--")]
    if "--budget" in argv:
        budget = int(argv[argv.index("--budget") + 1])
    resolved, notes = resolve(touched)
    print(f"Task: {task}\nTouched: {', '.join(touched)}\n\nResolved view (innermost wins unless locked)")
    for r in sorted(resolved, key=lambda r: ["company", "project", "local"].index(r["layer"])):
        lk = " [LOCK]" if r["lock"] else ""
        print(f"  {r['layer']:<8}{r['src']:<29}{r['tier']:<7}{r['topic']}{lk}")
    for n in notes:
        print(f"  ! {n}")
    skills = SL.load(fix=True)
    name = SL.route(task, skills)
    sk = skills[name] if name else None
    refs = SL.refs_needed(task, name, sk) if sk else []
    gl = glossary(); text_for_terms = (task + " " + (sk["body"] if sk else "")).lower()
    terms = [t for t in gl if re.search(r"\b" + re.escape(t) + r"(e?s)?\b", text_for_terms)]
    root = open(f"{C}/ledgerd/AGENTS.md").read()
    parts = [("root AGENTS.md", root)]
    parts += [(f"rule {r['topic']}", r["block"]) for r in resolved if r["tier"] != "PREF"]
    parts += [(f"glossary {t}", gl[t]["text"]) for t in terms]
    if sk:
        parts.append((f"skill {name}", sk["body"]))
        parts += [(f"ref {r}", sk["refs"][r]) for r in refs]
    total = sum(tokens(p) for _, p in parts)
    print(f"\nCompiled bundle (skill: {name or 'none'})")
    for label, p in parts:
        print(f"  {label:<38}{tokens(p):>6,}")
    print(f"  {'total':<38}{total:>6,}   (the 903-line file alone was 16,162)")
    # verification
    print("\nVerification")
    req = json.load(open(f"{C}/company/required.json"))["required"]
    dec = json.load(open(f"{C}/ledgerd/declarations.json"))
    for k in req:
        print(f"  {'ok ' if k in dec else 'GAP'} required declaration {k}" + ("" if k in dec else " (company charter requires it)"))
    repo_paths = {os.path.relpath(os.path.join(d, f), REPO) for d, _, fs in os.walk(REPO) for f in fs}
    targets = set(re.findall(r"^([\w-]+):", open(f"{REPO}/Makefile").read(), re.M))
    bad = []
    for label, p in parts:
        for tick in sorted(set(re.findall(r"`([^`]+)`", p))):
            if tick.startswith("rules/"):
                if not os.path.exists(f"{C}/ledgerd/{tick}"):
                    bad.append(f"{label}: charter file {tick} does not exist")
            elif re.match(r"[\w./-]+\.(py|md|txt)$", tick) and "/" in tick and not tick.startswith(("references/", "docs/adr")):
                if tick not in repo_paths:
                    bad.append(f"{label}: path {tick} does not exist")
            m = re.match(r"make ([\w-]+)$", tick)
            if m and m.group(1) not in targets:
                bad.append(f"{label}: make target `{tick}` does not exist")
    for b in sorted(set(bad)):
        print(f"  FAIL {b}")
    if sk:
        for t, e in gl.items():
            for w in e["banned"]:
                if re.search(r"\b" + re.escape(w) + r"\b", sk["body"], re.I):
                    print(f"  WARN skill {name} uses '{w}'; glossary says use '{t}'")
    iron = [r for r in resolved if r["tier"] == "IRON"]
    print(f"  ok  {len(iron)} IRON rules in scope, all present in the bundle")
    print(f"  {'ok ' if total <= budget else 'FAIL'} budget {total:,} <= {budget:,}")

if __name__ == "__main__":
    main(sys.argv[1:])
