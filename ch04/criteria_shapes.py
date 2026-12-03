"""Listing 4.4: sort acceptance criteria into shapes a machine can run, and say what each one is missing.

Shapes: example (an exact value for a named input), invariance (something that must stay the same),
threshold (a measured limit), prohibition (something that must not happen), and EARS-style event or
unwanted-behaviour requirements (When ..., the X shall ... / If ..., then the X shall ...). Anything else
is "unshaped": a person must rewrite it before an agent can be held to it.
usage: python3 criteria_shapes.py samples/kes412_contract.md samples/kes412_draft.md samples/kes418_criteria.md
"""
import re, sys
from contract_lint import parse

SHAPES = [  # (shape, pattern, what a runnable check needs)
    ("event",       re.compile(r"^when\b.+\bshall\b", re.I),                       ["trigger", "response"]),
    ("unwanted",    re.compile(r"^if\b.+\bthen\b.+\bshall\b", re.I),               ["trigger", "response"]),
    ("prohibition", re.compile(r"^no\b|\bnever\b|\bmust not\b|\bis not\b", re.I),  ["scope"]),
    ("threshold",   re.compile(r"\b(under|below|at most|within|less than)\s+\d", re.I), ["number", "unit", "where measured"]),
    ("invariance",  re.compile(r"\b(still|unchanged|as before)\b", re.I),          ["named input", "named check"]),
    ("example",     re.compile(r"\b(exactly|yields|returns|equals)\b.*\d", re.I),   ["named input", "number"]),
]
NEEDS = {
    "named input": re.compile(r"[\w/.-]+\.(csv|json|md|py)\b|`[^`]+`"),
    "number": re.compile(r"\d"),
    "unit": re.compile(r"\b(seconds?|ms|minutes?|rows?|GBP|%)\b", re.I),
    "where measured": re.compile(r"\b(on the CI runner|in CI|on staging|in production|p\d\d)\b", re.I),
    "named check": re.compile(r"\btest_\w+|\(\w+\)"),
    "scope": re.compile(r"\bunder\s+[\w/]+/|\bin\s+[\w/]+/|\bon this branch\b", re.I),
    "trigger": re.compile(r"^(when|if)\s+\S+", re.I),
    "response": re.compile(r"\bshall\s+\S+", re.I),
}

def shape(criterion):
    for name, pat, needs in SHAPES:
        if pat.search(criterion):
            missing = [n for n in needs if not NEEDS[n].search(criterion)]
            return name, missing
    return "unshaped", ["a value or condition that can fail"]

def check_name(criterion, kind):
    named = re.search(r"\b(test_\w+)", criterion)
    if named: return named.group(1) + "  (named in the criterion)"
    words = re.findall(r"[a-z0-9]+", criterion.lower())[:6]
    return f"test_{kind}_" + "_".join(w for w in words if len(w) > 2)[:48]

def report(path):
    crit = [c.lstrip("- ").strip() for c in parse(open(path).read()).get("acceptance criteria", []) if c.strip()]
    runnable = 0
    print(f"{path}: {len(crit)} criteria")
    for c in crit:
        kind, missing = shape(c)
        ok = kind != "unshaped" and not missing
        runnable += ok
        print(f"  {kind:<11} {'runnable' if ok else 'missing: ' + ', '.join(missing)}")
        print(f"              {c[:92]}")
        if ok: print(f"              -> {check_name(c, kind)}")
    print(f"  {runnable}/{len(crit)} can become a check without a person rewriting them\n")
    return runnable, len(crit)

if __name__ == "__main__":
    for p in sys.argv[1:] or ["samples/kes412_contract.md", "samples/kes412_draft.md", "samples/kes418_criteria.md"]:
        report(p)
