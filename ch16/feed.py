"""Synthetic upstream releases for Kestrel's pinned dependencies (fictional; seeded). Night 1 is Tue 11 Jan 2028.
Each release: package, version, kind (patch|minor|major), age in hours when night 1 runs, security advisory flag,
and what an agent run does with it: 'ok', 'fix' (needs a small code change, then passes), 'flaky' (fails 1 night in 3),
'poison' (can never pass in the sandbox). Every number is an assumption of the lab."""
import random

def releases(nights=15, seed=16):
    r = random.Random(seed)
    out = []
    # night 1 backlog: 46 outdated pins, 37 of them older than the mirror's 72 h hold
    shapes = ([("patch", "ok")] * 24 + [("patch", "flaky")] * 2 + [("minor", "ok")] * 5 + [("minor", "fix")] * 2 +
              [("minor", "poison")] + [("major", "ok")] + [("major", "fix")] + [("major", "poison")])
    for i, (kind, how) in enumerate(shapes):
        out.append({"pkg": f"pkg{i:02d}", "ver": "x.y.1", "kind": kind, "how": how, "night": 1,
                    "age_h": r.randint(80, 2000), "security": False})
    names = {33: "cryptography", 36: "celery", 30: "pydantic"}          # three that readers will recognise
    for i, n in names.items(): out[i]["pkg"] = n
    for j in range(9):                                                 # released in the last three days
        out.append({"pkg": f"new{j:02d}", "ver": "x.y.1", "kind": "patch", "how": "ok", "night": 1,
                    "age_h": r.randint(2, 70), "security": False})
    # later nights: 0-5 new releases a night, one of them a security fix on night 6
    for night in range(2, nights + 1):
        for k in range(r.randint(0, 5)):
            kind = r.choices(["patch", "minor", "major"], [70, 25, 5])[0]
            how = r.choices(["ok", "fix", "flaky", "poison"], [80, 12, 5, 3])[0]
            out.append({"pkg": f"n{night:02d}p{k}", "ver": "x.y.1", "kind": kind, "how": how, "night": night,
                        "age_h": 0, "security": False})
    out.append({"pkg": "urllib3", "ver": "2.6.4", "kind": "patch", "how": "ok", "night": 6, "age_h": 5, "security": True})
    return out
