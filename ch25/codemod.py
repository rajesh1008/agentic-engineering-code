"""Listing 25.3: a deterministic codemod for one 2029 removal: django.utils.functional.cached_property -> functools.
The agent wrote and tested this script; the script, not the agent, edits the files.
usage: python3 codemod.py ROOT [--write]"""
import ast, os, sys

OLD_MOD, NAME, NEW_MOD = "django.utils.functional", "cached_property", "functools"

def _read(p):
    with open(p) as fh:
        return fh.read()


def rewrite(src):
    """Return (new_src, notes). Only whole import lines are rewritten; anything else is flagged, never edited."""
    tree = ast.parse(src); lines = src.splitlines(keepends=True); notes = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == OLD_MOD and node.end_lineno == node.lineno:
            keep = [a for a in node.names if a.name != NAME]; moved = [a for a in node.names if a.name == NAME]
            if not moved: continue
            alias = lambda a: a.name + (f" as {a.asname}" if a.asname else "")
            new = f"from {NEW_MOD} import {', '.join(alias(a) for a in moved)}\n"
            if keep: new += f"from {OLD_MOD} import {', '.join(alias(a) for a in keep)}\n"
            lines[node.lineno - 1] = new; notes.append(f"line {node.lineno}: rewrote import")
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == NAME and isinstance(node.value, ast.Name) and node.value.id == "functional":
            notes.append(f"line {node.lineno}: FLAG attribute use functional.{NAME} (needs a person or an agent task)")
    new_src = "".join(lines)
    ast.parse(new_src)                                  # never write a file that does not parse
    return new_src, notes

def run(root, write):
    changed = flagged = scanned = 0
    for d, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            if not f.endswith(".py"): continue
            p = os.path.join(d, f); scanned += 1
            src = _read(p); new, notes = rewrite(src)
            if new != src: changed += 1
            flagged += sum("FLAG" in n for n in notes)
            for n in notes: print(f"  {os.path.relpath(p, root)} {n}")
            if write and new != src:
                with open(p, "w") as fh: fh.write(new)
    print(f"scanned {scanned} files: {changed} rewritten, {flagged} flagged" + ("" if write else " (dry run)"))
    return changed, flagged

if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "sample_ledgerd"
    run(root, "--write" in sys.argv)
