"""Map a legacy module without running it: functions, sizes, callers, module state written, flags read, dead code.
Every row carries a file:line so a person can check it. usage: python3 recon_map.py [path]"""
import ast, sys, os, collections

def analyse(path):
    src = open(path).read(); tree = ast.parse(src); rel = os.path.relpath(path)
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    consts = {t.id: n.lineno for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Name) and t.id.isupper()}
    state = {t.id: n.lineno for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
             if isinstance(t, ast.Name) and t.id.startswith("_") or (isinstance(t, ast.Name) and isinstance(n.value, ast.Dict))}
    callers = collections.defaultdict(set); reads = collections.defaultdict(set); writes = collections.defaultdict(set)
    branches = {}
    for name, fn in funcs.items():
        b = 0
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in funcs:
                callers[node.func.id].add(name)
            if isinstance(node, ast.Name) and node.id in consts:
                reads[node.id].add(name)
            if isinstance(node, ast.Global):
                for g in node.names: writes[g].add(f"{name} (global)")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id in state and node.func.attr in ("clear", "update", "setdefault", "append"):
                writes[node.func.value.id].add(name)
            if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store) and isinstance(node.value, ast.Name):
                writes[node.value.id].add(name)
            if isinstance(node, (ast.If, ast.For, ast.While, ast.IfExp, ast.comprehension)):
                b += 1
        branches[name] = b
    print(f"{rel}: {len(src.splitlines())} lines, {len(funcs)} functions")
    print("functions (file:line, length, branch points, called by)")
    for name, fn in sorted(funcs.items(), key=lambda kv: -(kv[1].end_lineno - kv[1].lineno)):
        who = ", ".join(sorted(callers[name])) or "NO CALLERS IN MODULE"
        print(f"  {rel}:{fn.lineno:<4d} {name:24s} {fn.end_lineno - fn.lineno + 1:4d} lines {branches[name]:3d} branch points  <- {who}")
    print("module constants and who reads them")
    lists = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
             if isinstance(t, ast.Name) and isinstance(n.value, ast.List) and n.value.elts}
    for c, ln in consts.items():
        extra = ""
        if c in lists and all(isinstance(e, ast.Constant) for e in lists[c].elts):
            vals = [e.value for e in lists[c].elts]
            extra = f"  [{len(vals)} values, {min(vals)} .. {max(vals)}]"
        print(f"  {rel}:{ln:<4d} {c:18s} read by {', '.join(sorted(reads[c])) or 'NOBODY'}{extra}")
    print("module state written at runtime")
    for s, ln in state.items():
        if writes[s]:
            print(f"  {rel}:{ln:<4d} {s:18s} written by {', '.join(sorted(writes[s]))}")
    flags = [ln for ln, t in enumerate(src.splitlines(), 1) if "if ENABLE_" in t]
    for ln in flags:
        print(f"  flag branch at {rel}:{ln}: {src.splitlines()[ln - 1].split('#')[0].strip()} (value at {rel}:{consts.get('ENABLE_FUZZY_V2')})")

if __name__ == "__main__":
    analyse(sys.argv[1] if len(sys.argv) > 1 else "legacy/matching_engine_2016.py")
