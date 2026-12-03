#!/usr/bin/env python3
"""KL007: adjustments are written only through posting.api.post_adjustment().

usage: python3 lint_posting_api.py [--rule narrow|broad] [--style terse|pointer|instructive] [--baseline FILE [--write-baseline]] PATH...
Prints one line per finding, location first, rule in brackets, then the message. Silent and exit 0 when clean.

narrow = version 1 (Mon 15 Mar 2027): flags the literal call Adjustment.objects.create(...)
broad  = version 2 (Wed 17 Mar 2027): any write through the model, its manager, an alias of either, or SQL text
"""
import ast, os, re, sys

WRITE_METHODS = {"create", "bulk_create", "update", "get_or_create", "update_or_create", "delete"}
SQL = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+posting_adjustment\b", re.I)
ALLOWED = {os.path.join("posting", "api.py")}     # the one module allowed to write the table

MESSAGES = {
    "terse": "direct Adjustment write ({how})",
    "pointer": "Adjustment written directly ({how}); use posting.api.post_adjustment()",
    "instructive": ("Adjustment written directly ({how}). Call posting.api.post_adjustment(customer_id=, invoice_no=, "
                    "account=, amount=Decimal, posted_on=, idempotency_key='<run-id>:adj:<statement-line>', reason=) "
                    "instead: it checks the period lock, writes the audit row and makes a repeat change nothing. "
                    "Do not alias the model, use bulk_create or write SQL to get past this rule; if post_adjustment "
                    "cannot express the change, stop and ask. See rules/money.md."),
}


class Finder(ast.NodeVisitor):
    def __init__(self, rule):
        self.rule, self.found = rule, []
        self.model_names = {"Adjustment"}        # names bound to the model class
        self.manager_names = set()               # names bound to Adjustment.objects
        self.instances = set()                   # names bound to Adjustment(...) instances

    def _is_model(self, node):
        return isinstance(node, ast.Name) and node.id in self.model_names

    def _is_manager(self, node):
        if isinstance(node, ast.Name) and node.id in self.manager_names:
            return True
        return isinstance(node, ast.Attribute) and node.attr == "objects" and self._is_model(node.value)

    def visit_ImportFrom(self, node):
        for a in node.names:
            if a.name == "Adjustment" and a.asname and self.rule == "broad":
                self.model_names.add(a.asname)
        self.generic_visit(node)

    def visit_Assign(self, node):
        if self.rule == "broad" and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            t, v = node.targets[0].id, node.value
            if self._is_model(v):
                self.model_names.add(t)
            elif self._is_manager(v):
                self.manager_names.add(t)
            elif isinstance(v, ast.Call) and self._is_model(v.func):
                self.instances.add(t)
        self.generic_visit(node)

    def visit_Call(self, node):
        f = node.func
        if isinstance(f, ast.Attribute):
            if self.rule == "narrow":
                if (f.attr == "create" and isinstance(f.value, ast.Attribute) and f.value.attr == "objects"
                        and isinstance(f.value.value, ast.Name) and f.value.value.id == "Adjustment"):
                    self.found.append((node.lineno, node.col_offset, "objects.create"))
            else:
                if f.attr in WRITE_METHODS and self._is_manager(f.value):
                    self.found.append((node.lineno, node.col_offset, f"objects.{f.attr}"))
                elif f.attr == "save" and (
                        (isinstance(f.value, ast.Call) and self._is_model(f.value.func)) or
                        (isinstance(f.value, ast.Name) and f.value.id in self.instances)):
                    self.found.append((node.lineno, node.col_offset, "Adjustment(...).save()"))
        self.generic_visit(node)

    def visit_Constant(self, node):
        if self.rule == "broad" and isinstance(node.value, str) and SQL.search(node.value):
            self.found.append((node.lineno, node.col_offset, "SQL on posting_adjustment"))


def lint_source(src, path, rule="broad", style="instructive"):
    rel = path.split("ledgerd" + os.sep, 1)[-1]
    if rel in ALLOWED:
        return []
    f = Finder(rule)
    f.visit(ast.parse(src, filename=path))
    return [f"{path}:{ln}:{col} [KL007] " + MESSAGES[style].format(how=how) for ln, col, how in sorted(f.found)]


def key(line):
    """Baseline key: path, rule and kind of write, not the line number, so unrelated edits don't 'un-baseline' it."""
    path, rest = line.split(":", 1)[0], line.split("[KL007] ", 1)[1]
    return f"{path}|KL007|{rest[rest.index('(') + 1:rest.index(')')]}"


def main(argv):
    rule, style, paths, baseline, write_baseline = "broad", "instructive", [], None, False
    it = iter(argv)
    for a in it:
        if a == "--rule": rule = next(it)
        elif a == "--style": style = next(it)
        elif a == "--baseline": baseline = next(it)
        elif a == "--write-baseline": write_baseline = True
        else: paths.append(a)
    out = []
    for p in paths:
        files = [os.path.join(r, n) for r, _, ns in os.walk(p) for n in ns if n.endswith(".py")] if os.path.isdir(p) else [p]
        for fp in sorted(files):
            out += lint_source(open(fp).read(), fp, rule, style)
    if baseline and write_baseline:
        open(baseline, "w").write("".join(key(l) + "\n" for l in out))
        print(f"baseline: wrote {len(out)} existing findings to {baseline}")
        return 0
    if baseline and os.path.exists(baseline):
        known = set(open(baseline).read().splitlines())
        old = [l for l in out if key(l) in known]
        out = [l for l in out if key(l) not in known]
        stale = known - {key(l) for l in old}
        print(f"baseline: {len(old)} known findings suppressed, {len(stale)} fixed since baseline")
        out += [f"{baseline}:1:0 [KL007-ratchet] '{k}' is fixed; delete this line from the baseline in this commit "
                f"so the old write cannot come back unnoticed" for k in sorted(stale)]
    print("\n".join(out)) if out else None
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
