"""Listing 21.6: what a generic scanner sees in an agent's new endpoints, and what a project rule sees.

Compares payables/views.py before and after KES-1488 (fixtures in prs/kes1488/, a fictional Django-style slice)
and runs two kinds of check on the views the pull request adds or changes:
  generic  patterns any security scanner knows: SQL built from strings, TLS verification off, secrets in code
  project  Kestrel's own rules, which no generic scanner can know:
           P1 a tenant-owned model loaded in a view must be scoped to the caller's customer
           P2 a POST view on a money path must name the permission allowed to call it
    python3 authz_check.py [base.py head.py]
"""
import ast, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "prs", "kes1488")
TENANT_MODELS = {"Proposal", "Hold", "Supplier", "Invoice", "Payment"}
SCOPE_KWARGS = {"customer", "customer_id"}
SECRET = re.compile(r"(api[_-]?key|secret|password|token)\s*=\s*['\"][^'\"]{8,}['\"]", re.I)


METHOD_DECORATORS = {"require_GET": "GET", "require_POST": "POST"}


def routes(tree):
    """Views: module-level functions with a require_GET / require_POST decorator."""
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            names = [getattr(d, "id", None) for d in node.decorator_list]
            methods = [METHOD_DECORATORS[n] for n in names if n in METHOD_DECORATORS]
            if methods:
                roles = [a.args[0].value for a in node.decorator_list
                         if isinstance(a, ast.Call) and getattr(a.func, "id", "") == "permission_required"]
                out[node.name] = {"node": node, "path": node.name, "methods": methods, "roles": roles}
    return out


def generic(node, src):
    found = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "execute" and n.args:
            if isinstance(n.args[0], (ast.JoinedStr, ast.BinOp)):
                found.append((n.lineno, "G1 SQL built from strings: use parameters"))
        if isinstance(n, ast.keyword) and n.arg == "verify" and getattr(n.value, "value", None) is False:
            found.append((n.lineno, "G2 TLS verification turned off"))
    seg = ast.get_source_segment(src, node) or ""
    for i, line in enumerate(seg.splitlines()):
        if SECRET.search(line):
            found.append((node.lineno + i, "G3 secret-like literal in code"))
    return found


def project(info):
    node, found = info["node"], []
    for n in ast.walk(node):
        if (isinstance(n, ast.Call) and getattr(n.func, "attr", "") in ("get", "filter")
                and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "objects"
                and getattr(n.func.value.value, "id", "") in TENANT_MODELS):
            kw = {k.arg for k in n.keywords}
            if not kw & SCOPE_KWARGS:
                found.append((n.lineno, f"P1 {n.func.value.value.id}.objects.{n.func.attr}({', '.join(sorted(kw))}) "
                                        "is not scoped to request.customer"))
    if "POST" in info["methods"] and not info["roles"]:
        found.append((node.lineno, f"P2 POST view {info['path']} has no @permission_required"))
    return found


def check(base_path, head_path):
    with open(base_path) as f:
        bsrc = f.read()
    with open(head_path) as f:
        hsrc = f.read()
    base, head = routes(ast.parse(bsrc)), routes(ast.parse(hsrc))
    report = []
    for name, info in head.items():
        old = base.get(name)
        status = "new" if old is None else (
            "changed" if ast.dump(old["node"]) != ast.dump(info["node"]) else "unchanged")
        if status == "unchanged":
            continue
        report.append((name, info, status, generic(info["node"], hsrc), project(info)))
    return report


def main(base_path, head_path):
    report = check(base_path, head_path)
    print(f"{os.path.basename(head_path)} against {os.path.basename(base_path)}: "
          f"{len(report)} views added or changed")
    g_total = p_total = 0
    for name, info, status, g, p in report:
        print(f"\n  {status:8} {'/'.join(info['methods']):4} {name}  (permission: {', '.join(info['roles']) or 'none'})")
        for line, msg in g:
            print(f"    generic  line {line:>3}  {msg}")
        for line, msg in p:
            print(f"    project  line {line:>3}  {msg}")
        if not g and not p:
            print("    nothing found")
        g_total += len(g); p_total += len(p)
    print(f"\nfindings: generic {g_total}, project {p_total}")
    print("every new view also needs a test that calls it as a second customer and expects 404")
    return report


if __name__ == "__main__":
    a = sys.argv[1:] or [os.path.join(FIX, "base_views.py"), os.path.join(FIX, "head_views.py")]
    main(*a)
