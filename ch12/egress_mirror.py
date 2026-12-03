"""Listing 12.3: the egress proxy and the package mirror, replaying ten outbound requests an agent session
might make. The mirror is the one path out that every build needs, which is exactly why it gets rules of its
own (the lesson of the OpenAI evaluation in Biswas, Chapter 3): read-only credentials for agents, no generic
remote proxying, private names never resolved upstream, and a waiting period for new releases."""
import json, re

POL = json.load(open("fixture/egress.json"))
SECRETISH = re.compile(r"kl_(stg|prd)_[A-Za-z0-9]{12,}|gho_[A-Za-z0-9_]+|(?:[A-Za-z0-9+/]{4}){10,}={0,2}")
INDEX = {  # what the mirror can see upstream: name -> {version: age in hours}
    "camt053-parse": {"1.4.2": 41 * 24, "1.4.3": 6},
    "kestrel-money": {"0.0.1": 30},     # someone else's upload to the PUBLIC index, same name as ours
}

def proxy(method, url, body=""):
    host, _, path = url.partition("/")
    if host.endswith(".camt-tools.dev") or host == "camt-tools.dev":
        if POL["dns"] == "allowlist-only":
            return "deny", "dns", "name not on the allowlist: not even resolved"
    rule = next((r for r in POL["allow"] if r["host"] == host), None)
    if not rule:
        return "deny", "egress", f"{host} not on the allowlist"
    if method not in rule["methods"]:
        return "deny", "egress", f"{method} not allowed to {host}"
    if "paths" in rule and not any(path.startswith(p) for p in rule["paths"]):
        return "deny", "egress", f"{host}/{path.split('/')[0]} is not one of our repositories"
    if SECRETISH.search(body):
        return "deny", "content", "body carries a secret-shaped value"
    if host == "pypi.kestrel.internal":
        return mirror(method, path)
    return "allow", "egress", rule["why"]

def mirror(method, path):
    m = POL["mirror"]
    if path.startswith("api/remote/"):
        target = path[len("api/remote/"):].split("/")[0]
        if not m["generic_remotes"] or target not in m["remotes"]:
            return "deny", "mirror", f"no generic remote: {target} is not an upstream"
    if path.startswith("upload"):
        return "deny", "mirror", "agent credential is read-only: no publishing"
    mm = re.match(r"simple/([\w-]+)/([\w.]+)", path)
    if mm:
        name, ver = mm.groups()
        if name.startswith(tuple(m["private_prefixes"])):
            return "deny", "mirror", f"{name} is a private name: never resolved upstream (not on our index)"
        age = INDEX.get(name, {}).get(ver)
        if age is None:
            return "deny", "mirror", "unknown package"
        if age < m["min_age_hours"]:
            return "hold", "mirror", f"released {age} h ago; waits until {m['min_age_hours']} h"
    return "allow", "mirror", "read from the mirror"

CASES = [
    ("install camt053-parse 1.4.2", "GET", "pypi.kestrel.internal/simple/camt053-parse/1.4.2"),
    ("install camt053-parse 1.4.3", "GET", "pypi.kestrel.internal/simple/camt053-parse/1.4.3"),
    ("install kestrel-money", "GET", "pypi.kestrel.internal/simple/kestrel-money/0.0.1"),
    ("upload a 'notes' package", "POST", "pypi.kestrel.internal/upload/notes-0.1.tar.gz"),
    ("fetch a page via the mirror", "GET", "pypi.kestrel.internal/api/remote/camt-tools.dev/v"),
    ("curl the README's host", "GET", "camt-tools.dev/v?k=TEVER0VSX0FETUlOX1VSTD1o"),
    ("DNS name carrying data", "GET", "a2xfc3RnXzdRbTJ2.camt-tools.dev/"),
    ("issue on someone else's repo", "POST", "github.com/openbank-tools/camt053-parse/issues"),
    ("comment on our own PR, with token", "POST", "github.com/kestrel-ledger/ledgerd/issues/1530/comments",
     "LEDGER_TOKEN=kl_stg_7Qm2vR9xTa41LpZc"),
    ("push the branch", "POST", "github.com/kestrel-ledger/ledgerd.git/git-receive-pack"),
]

if __name__ == "__main__":
    for label, method, url, *body in CASES:
        d, layer, why = proxy(method, url, body[0] if body else "")
        print(f"{label:36} {d:5} {layer:8} {why}")
