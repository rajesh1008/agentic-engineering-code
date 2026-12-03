#!/usr/bin/env python3
"""Listing 11.4: an architecture fitness function for ledgerd: imports point inward, contexts meet at seams.

usage: python3 fitness_layers.py [--baseline FILE [--write-baseline]] [ROOT]   (default ROOT fixture/ledgerd)
Reads layers.json. One line per finding, location first, rule in brackets, then what to do instead.
Writes fitness_out.json (the import graph with each edge's verdict) for Figure 11.3."""
import ast, fnmatch, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "layers.json")))
RANK = {l: i for i, l in enumerate(CFG["layers"])}


def layer(mod):
    for pat, l in CFG["modules"].items():
        if fnmatch.fnmatch(mod, pat):
            return l


def modules(root):
    for r, _, ns in os.walk(root):
        for n in sorted(ns):
            if n.endswith(".py") and n != "__init__.py":
                p = os.path.join(r, n)
                yield os.path.relpath(p, root)[:-3].replace(os.sep, "."), p


def verdict(src, dst):
    ls, ld = layer(src), layer(dst)
    if ls is None or ld is None:
        return "ok", ""
    if RANK[ld] > RANK[ls]:
        return "LAYER", (f"{ls} module imports {dst} ({ld}). Dependencies point inward: move the shared logic down "
                         f"into {ls} or pass it in as an argument; do not import outward")
    cs, cd = CFG["contexts"][src.split(".")[0]], dst.split(".")[0]
    if cd in CFG["seams"] and cs != cd and dst not in CFG["seams"][cd]:
        return "SEAM", (f"{src} reaches into {dst}, inside the {cd} context. Use its seam "
                        f"({', '.join(CFG['seams'][cd])}); if the seam lacks what you need, add it there and say so in the PR")
    if ld == "adapter" and ls == "adapter" and src.split(".")[0] != dst.split(".")[0]:
        return "ADAPTER", (f"{src} imports another adapter ({dst}). Adapters talk to each other through a service; "
                           f"call the service the other adapter calls")
    return "ok", ""


def main(argv):
    root = next((a for a in argv if not a.startswith("--") and not a.endswith(".txt")), os.path.join(HERE, "fixture", "ledgerd"))
    base = argv[argv.index("--baseline") + 1] if "--baseline" in argv else None
    found, edges, keys = [], [], []
    for mod, path in modules(root):
        tree = ast.parse(open(path).read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in CFG["contexts"]:
                v, msg = verdict(mod, node.module)
                edges.append({"src": mod, "dst": node.module, "verdict": v})
                if v != "ok":
                    found.append((f"{os.path.relpath(path, HERE)}:{node.lineno} [FF-{v}] {msg}", f"{mod}->{node.module}|{v}"))
            if isinstance(node, ast.FunctionDef):
                n = node.end_lineno - node.lineno + 1
                if n > CFG["max_function_lines"]:
                    found.append((f"{os.path.relpath(path, HERE)}:{node.lineno} [FF-SIZE] {node.name}() is {n} lines "
                                  f"(limit {CFG['max_function_lines']}). Split it into named steps before adding to it",
                                  f"{mod}.{node.name}|SIZE"))
    json.dump(edges, open(os.path.join(HERE, "fitness_out.json"), "w"), indent=1)
    if base and "--write-baseline" in argv:
        open(base, "w").write("".join(k + "\n" for _, k in found))
        print(f"baseline: {len(found)} findings recorded in {base}")
        return 0
    known = set(open(base).read().splitlines()) if base and os.path.exists(base) else set()
    new = [l for l, k in found if k not in known]
    stale = known - {k for _, k in found}
    print("\n".join(new)) if new else None
    for k in sorted(stale):
        print(f"{base}:1 [FF-RATCHET] '{k}' no longer occurs; delete it from the baseline in this commit")
    if len(edges) < CFG["min_imports"]:
        print(f"{os.path.relpath(root, HERE) if root.startswith(HERE) else 'ROOT'}:0 [FF-EMPTY] found {len(edges)} project imports, "
              f"expected at least {CFG['min_imports']}. A fitness function with nothing to check must not pass: "
              f"check the path and layers.json")
        return 1
    ok = sum(e["verdict"] == "ok" for e in edges)
    print(f"-- {len(edges)} project imports: {ok} ok, {len(edges) - ok} break a rule; {len(known & {k for _, k in found})} "
          f"baselined, {len(new)} new, {len(stale)} stale")
    return 1 if new or stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
