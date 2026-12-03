"""kit.py: load the earlier chapters' modules so Chapter 30 can compose them end to end.

Each chapter folder is a flat set of scripts that import their siblings by name (budget_guard imports prices,
auditpack imports rulepack). load() puts one chapter folder on sys.path just long enough to import a module under a
unique name, so two chapters' ledger.py files never collide. Standard library only; no network call.
"""
import importlib.util
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_cache = {}


def load(chapter, module):
    """load("ch28", "policy") -> the module object from code-repo/ch28/policy.py."""
    key = f"{chapter}_{module}"
    if key in _cache:
        return _cache[key]
    folder = os.path.join(REPO, chapter)
    path = os.path.join(folder, f"{module}.py")
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, folder)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(folder)
    _cache[key] = mod
    return mod


# The pieces the capstone composes, by the chapter that built them.
PIECES = [
    ("ch04", "contract_lint", "intent contract lint: seven sections, falsifiable criteria, tagged claims"),
    ("ch11", "lint_posting_api", "KL007: only posting/api.py may write adjustments"),
    ("ch20", "evalkit", "pass@k, pass^k, Wilson intervals"),
    ("ch22", "telemetry", "OpenTelemetry-shaped spans on a virtual clock"),
    ("ch23", "effects", "idempotent side effects keyed on business identity"),
    ("ch26", "budget_guard", "per-item budgets that throw"),
    ("ch26", "prices", "the price table and call_cost()"),
    ("ch27", "depcheck", "the new-dependency gate"),
    ("ch28", "rulepack", "org charter releases, pins and the cascade"),
    ("ch28", "policy", "policy as code with decision levels, deny overrides"),
    ("ch28", "auditlog", "the hash-chained audit trail"),
    ("ch29", "supervise", "personal parallel-agent limits"),
]


if __name__ == "__main__":
    for ch, mod, what in PIECES:
        m = load(ch, mod)
        print(f"{ch}/{mod + '.py':<20} {len([n for n in dir(m) if not n.startswith('_')]):>3} names  {what}")
