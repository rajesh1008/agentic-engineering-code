"""Audit a harness by Ford's four kinds and Boeckeler's three regulation categories (Listing 2.1).

guide  = descriptive, before the agent acts (feedforward)   guard  = normative, before (blocks an action)
sensor = descriptive, after (reports)                       check  = normative, after (passes or fails work)
"""
from collections import Counter, defaultdict

CONTROLS = [  # (name, kind, category, computational?)
    ("AGENTS.md repository map",                "guide",  "maintainability", False),
    ("Money and idempotency rules in AGENTS.md", "guide", "maintainability", False),
    ("Task-contract template",                  "guide",  "behaviour",       False),
    ("ruff lint in CI",                         "check",  "maintainability", True),
    ("no-float-money custom lint",              "check",  "maintainability", True),
    ("import-boundary check (matching/ isolated)", "check", "architecture",  True),
    ("pre-commit hook blocking edits to migrations/", "guard", "architecture", True),
    ("Agent cannot read production secrets",    "guard",  "behaviour",       True),
    ("Agent may not merge; owner approval required", "guard", "behaviour",   True),
    ("unit and integration tests in CI",        "check",  "behaviour",       True),
    ("AI review pass on each PR",               "check",  "behaviour",       False),
    ("architecture-drift report (weekly)",      "sensor", "architecture",    False),
    ("escaped-defect log reviewed monthly",     "sensor", "behaviour",       False),
]
KINDS = ["guide", "guard", "check", "sensor"]

grid = defaultdict(Counter)
for name, kind, cat, comp in CONTROLS:
    grid[cat][kind] += 1

print(f"{'category':15} guide/guard/check/sensor  computational share")
for cat in ["maintainability", "architecture", "behaviour"]:
    row = "/".join(str(grid[cat][k]) for k in KINDS)
    items = [c for c in CONTROLS if c[2] == cat]
    share = sum(c[3] for c in items) / len(items)
    print(f"{cat:15} {row:24} {share:.0%}")

print("\ngaps (kind missing in a category):")
for cat in ["maintainability", "architecture", "behaviour"]:
    missing = [k for k in KINDS if grid[cat][k] == 0]
    print(f"  {cat:15} " + (("no " + ", no ".join(missing)) if missing else "none"))

ff = sum(1 for c in CONTROLS if c[1] in ("guide", "guard"))
print(f"\nfeedforward (guide+guard): {ff}   feedback (check+sensor): {len(CONTROLS) - ff}")
print("inferential-only controls:", sum(1 for c in CONTROLS if not c[3] and c[1] != "guide"),
      "(checks/sensors that rely on a model or a person)")
