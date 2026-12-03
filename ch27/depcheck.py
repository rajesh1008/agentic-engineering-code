"""Listing 27.1: a new-dependency gate for agent pull requests.

The mirror in Chapter 12 holds every new *version* for 72 hours. That rule
says nothing about a *project* nobody has heard of. This gate looks at each
package a pull request introduces (not upgrades) and asks the questions a
careful engineer would ask before typing `pip install`.

Everything here is synthetic: the index snapshot, dates and counts are
invented for the Kestrel case. No network call is made.
"""
import random
from datetime import date

TODAY = date(2030, 12, 3)
POPULAR = ["django", "requests", "lxml", "celery", "pydantic", "psycopg",
           "openpyxl", "pdfminer-six", "python-dateutil", "camt053-parse"]
PRIVATE_PREFIXES = ("kestrel-", "kmoney")
# Names Kestrel's own agents proposed that did not resolve at the time,
# mined from the trace archive (Chapter 22) and the usage ledger (Chapter 26).
HALLUCINATION_LOG = {"camtparse-ng", "django-reconcile-tools", "mt940-plus",
                     "pyiso20022-statements", "celery-retry-utils"}


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def mirror_allows(meta):
    """Chapter 12's rule: a version must be at least 72 hours old."""
    return meta is not None and (TODAY - meta["version_date"]).days * 24 >= 72


def check(name, meta):
    """Return (verdict, flags). BLOCK, REVIEW or PASS."""
    flags = []
    if meta is None:
        return "BLOCK", ["does not exist on the index (hallucinated name)"]
    if name.startswith(PRIVATE_PREFIXES):
        return "BLOCK", ["private prefix on the public index (dependency confusion)"]
    age = (TODAY - meta["first_release"]).days
    if age < 90:
        flags.append(f"project is {age} days old")
    if meta["maintainer_projects"] <= 1:
        flags.append("maintainer has no other projects")
    if meta["reverse_deps"] == 0:
        flags.append("nothing else depends on it")
    if meta["repo_created"] is None:
        flags.append("no source repository")
    elif abs((meta["repo_created"] - meta["first_release"]).days) <= 7:
        flags.append("repository created the week of first release")
    if meta.get("readme_copied_from"):
        flags.append(f"README copied from {meta['readme_copied_from']}")
    near = [p for p in POPULAR if p != name and edit_distance(name, p) <= 2]
    if near:
        flags.append(f"name within 2 edits of {near[0]}")
    if name in HALLUCINATION_LOG:
        flags.append("name is in Kestrel's hallucination log")
    if near:
        return "BLOCK", flags
    strong = name in HALLUCINATION_LOG or meta.get("readme_copied_from")
    if strong and age < 180:
        return "BLOCK", flags
    if len(flags) >= 2:
        return "REVIEW", flags
    return "PASS", flags


def pr_2988():
    meta = {"first_release": date(2030, 11, 12), "version_date": date(2030, 11, 24),
            "maintainer_projects": 1, "reverse_deps": 0,
            "repo_created": date(2030, 11, 11), "readme_copied_from": "camt053-parse"}
    return "camtparse-ng", meta


def year_of_introductions(seed=2988):
    """61 new top-level dependencies proposed in Kestrel PRs during 2030."""
    rng = random.Random(seed)
    items = []
    for i in range(52):  # established projects
        items.append((f"lib-{i:02d}", {
            "first_release": date(2030 - rng.randint(2, 12), rng.randint(1, 12), 1),
            "version_date": date(2030, rng.randint(1, 11), 1),
            "maintainer_projects": rng.randint(2, 40), "reverse_deps": rng.randint(3, 4000),
            "repo_created": date(2016, 1, 1), "readme_copied_from": None}, "person" if i < 30 else "agent"))
    for i in range(5):  # young but genuine: new projects from known maintainers
        items.append((f"newlib-{i}", {
            "first_release": date(2030, 11 - i, 1), "version_date": date(2030, 11, 20),
            "maintainer_projects": 1 + (i % 2) * 6, "reverse_deps": i % 3,
            "repo_created": date(2029, 6, 1), "readme_copied_from": None}, "person"))
    items.append(("mt940-plus", None, "agent"))
    items.append(("django-reconcile-tools", None, "agent"))
    items.append(("kmoney-common", {"first_release": date(2030, 6, 2), "version_date": date(2030, 6, 2),
                                    "maintainer_projects": 1, "reverse_deps": 0,
                                    "repo_created": None, "readme_copied_from": None}, "agent"))
    items.append(("requets", {"first_release": date(2029, 3, 3), "version_date": date(2029, 3, 3),
                              "maintainer_projects": 1, "reverse_deps": 0,
                              "repo_created": None, "readme_copied_from": None}, "person"))
    name, meta = pr_2988()
    items.append((name, meta, "agent"))
    return items


def main():
    name, meta = pr_2988()
    print(f"PR #2988 (kestrel-deps-bot) introduces {name}==0.3.1")
    print(f"  mirror 72 h rule on the version: {'allow' if mirror_allows(meta) else 'hold'}")
    verdict, flags = check(name, meta)
    print(f"  new-dependency gate: {verdict}")
    for f in flags:
        print(f"    - {f}")
    print()
    items = year_of_introductions()
    tally, by_source = {}, {}
    mirror_ok = 0
    for n, m, src in items:
        v, fl = check(n, m)
        tally[v] = tally.get(v, 0) + 1
        by_source.setdefault((src, v), 0)
        by_source[(src, v)] += 1
        mirror_ok += mirror_allows(m)
    print(f"Backtest: {len(items)} new dependencies proposed in 2030 PRs (synthetic)")
    print(f"  mirror would have allowed {mirror_ok} of {len(items)}")
    print(f"  {'verdict':8} {'total':>5} {'person':>7} {'agent':>6}")
    for v in ("PASS", "REVIEW", "BLOCK"):
        print(f"  {v:8} {tally.get(v, 0):>5} {by_source.get(('person', v), 0):>7} {by_source.get(('agent', v), 0):>6}")
    print("  blocked or held for review:")
    for n, m, src in items:
        v, fl = check(n, m)
        if v != "PASS":
            print(f"    {v:6} {n:24} {src:6} {fl[-1]}")


if __name__ == "__main__":
    main()
