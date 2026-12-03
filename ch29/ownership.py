"""Listing 29.4: does ownership follow the changes? Conway's law read from the trail.

For each agent change in a quarter the trail records the areas it touched and who approved it. Two areas that
change together often are, in practice, one piece of work; if their approvals come from only one area's owners,
the other area's owners never saw the half of the change that affects them. The check: for every pair of areas,
count the changes that touched both and the share approved by at least one owner of EACH area.
The trail here is synthetic (seed 2031, July-September 2031), with co-change rates and approval habits written
below as assumptions; the check itself is the one Kestrel ran. Standard library only."""
import itertools
import random

OWNERS = {   # area -> people who may approve changes there (Kestrel, after the April rotation; illustrative)
    "importers": {"Tom", "Priyanka", "Divya", "Anjali"},
    "format_registry": {"Anjali", "Rahul"},
    "matching": {"Tom", "Meera"},
    "posting": {"Tom", "Meera"},
    "payables": {"Ishaan", "Gareth"},
    "reporting": {"Gareth", "Divya"},
    "desk": {"Priyanka", "Sam"},
    "kflow": {"Rahul", "Anjali"},
}
SOLO = {"importers": 260, "format_registry": 40, "matching": 70, "posting": 55, "payables": 120,
        "reporting": 110, "desk": 90, "kflow": 85}          # single-area changes in the quarter
PAIRS = {  # (area, area): (changes touching both, chance the approver set includes an owner of each area)
    ("importers", "format_registry"): (64, 0.45),
    ("matching", "posting"): (38, 1.0),
    ("payables", "matching"): (29, 0.30),
    ("reporting", "posting"): (17, 0.55),
    ("desk", "matching"): (11, 0.90),
    ("kflow", "importers"): (9, 0.60),
    ("reporting", "payables"): (14, 0.85),
}


def trail(seed=2031):
    rng = random.Random(seed)
    rows = []
    for area, n in SOLO.items():
        for _ in range(n):
            rows.append(({area}, {rng.choice(sorted(OWNERS[area]))}))
    for (a, b), (n, both) in PAIRS.items():
        for _ in range(n):
            first = rng.choice(sorted(OWNERS[a]))
            appr = {first}
            if rng.random() < both:
                appr.add(rng.choice(sorted(OWNERS[b] - {first}) or sorted(OWNERS[b])))
            rows.append(({a, b}, appr))
    rng.shuffle(rows)
    return rows


def check(rows, min_changes=8):
    co = {}
    for areas, appr in rows:
        for a, b in itertools.combinations(sorted(areas), 2):
            n, covered = co.get((a, b), (0, 0))
            ok = bool(appr & OWNERS[a]) and bool(appr & OWNERS[b])
            co[(a, b)] = (n + 1, covered + ok)
    return sorted(((a, b, n, c) for (a, b), (n, c) in co.items() if n >= min_changes), key=lambda r: r[3] / r[2])


if __name__ == "__main__":
    rows = trail()
    multi = sum(len(a) > 1 for a, _ in rows)
    print(f"{len(rows)} agent changes, July-September 2031; {multi} touched two areas\n")
    print(f"{'areas changed together':34} {'changes':>7} {'both owners approved':>21}  shared owner")
    for a, b, n, c in check(rows):
        shared = ", ".join(sorted(OWNERS[a] & OWNERS[b])) or "-"
        flag = "  <- seam nobody owns" if c / n < 0.5 else ""
        print(f"{a + ' + ' + b:34} {n:7} {c:9} ({c / n:5.0%})   {shared}{flag}")
    lone = sum(1 for areas, appr in rows if len(areas) > 1
               and not all(appr & OWNERS[x] for x in areas))
    print(f"\ntwo-area changes missing an owner of one side: {lone} of {multi} ({lone / multi:.0%})")
