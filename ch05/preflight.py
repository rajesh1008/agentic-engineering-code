"""Session-start context budget check (a pre-flight), after Johnson's three tiers. Stdlib only.

Usage: python3 preflight.py <charter_dir> [--touch PATH ...] [--window N] [--save]
Reads instruction and rule files (front matter `always: true` or `paths: [globs]`) and MCP tool descriptions
(mcp/*.json; `on_demand: true` keeps a server out of the always-on tier). Tokens are estimated as characters / 4.
"""
import json, sys, re, glob, os, fnmatch

def tokens(text):
    return max(1, len(text) // 4)

def front(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = json.loads(v.strip()) if v.strip().startswith("[") else v.strip()
    return meta

def load(d):
    items = []
    for p in sorted(glob.glob(f"{d}/*.md") + glob.glob(f"{d}/rules/*.md")):
        text = open(p).read(); meta = front(text)
        items.append((os.path.relpath(p, d), tokens(text), meta.get("always") == "true", meta.get("paths", [])))
    for p in sorted(glob.glob(f"{d}/mcp/*.json")):
        spec = json.load(open(p))
        n = tokens(json.dumps(spec["tools"]))
        items.append((f"mcp:{spec['server']} ({len(spec['tools'])} tools)", n, not spec.get("on_demand"), []))
    return items

def main(argv):
    d = argv[0]; touch = []; window = 200_000; save = "--save" in argv
    if "--touch" in argv:
        touch = [a for a in argv[argv.index("--touch") + 1:] if not a.startswith("--")]
    if "--window" in argv:
        window = int(argv[argv.index("--window") + 1])
    items = load(d)
    always = [(n, t) for n, t, a, _ in items if a]
    scoped = [(n, t, g) for n, t, a, g in items if not a and g]
    lazy = [(n, t) for n, t, a, g in items if not a and not g]
    print(f"Context budget at session start: {d}")
    print(f"  Always-on: {sum(t for _, t in always):,} tokens")
    for n, t in always:
        print(f"    {n:<34}{t:>6,}")
    hit = [(n, t) for n, t, g in scoped if any(fnmatch.fnmatch(p, x) for p in touch for x in g)]
    print(f"  Path-scoped: {len(scoped)} files, {sum(t for _, t, _ in scoped):,} tokens if all loaded")
    for n, t in hit:
        print(f"    loads for this task: {n:<15}{t:>6,}")
    if lazy:
        print(f"  On demand (enable per session when needed): {', '.join(n for n, _ in lazy)}")
    total = sum(t for _, t in always) + sum(t for _, t in hit)
    print(f"  Transient: 0 tokens (cleared)\n  Total at turn 0: {total:,} / {window:,} ({total / window:.1%})")
    snap = f"{d}/.budget_snapshot.json"
    if os.path.exists(snap):
        old = json.load(open(snap)); grew = [(n, t - old[n]) for n, t, *_ in items if n in old and t != old[n]]
        new = [n for n, *_ in items if n not in old]
        print(f"  Since last snapshot: {sum(g for _, g in grew):+,} tokens" + (f"; new: {', '.join(new)}" if new else ""))
        for n, g in grew:
            print(f"    {n} {g:+,}")
    if save:
        json.dump({n: t for n, t, *_ in items}, open(snap, "w"), indent=1)

if __name__ == "__main__":
    main(sys.argv[1:])
