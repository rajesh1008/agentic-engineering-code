#!/usr/bin/env python3
"""Writes fixture/hook_timings.log: SYNTHETIC pre-commit timings for 8 weeks (seeded, so the book's numbers repeat).
Week of 22 Mar 2027: 'makemigrations --check' added to pre-commit (starts a Postgres container). Week of 5 Apr: moved to CI."""
import datetime, os, random
HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(2027)
CHECKS = {"ruff": 1.4, "no-float-money": 0.4, "task-request-id": 0.35, "token-lint": 0.6}
start = datetime.date(2027, 2, 15)
with open(os.path.join(HERE, "fixture", "hook_timings.log"), "w") as f:
    for w in range(8):
        monday = start + datetime.timedelta(weeks=w)
        checks = dict(CHECKS)
        if monday >= datetime.date(2027, 3, 15): checks["kl007-posting-api"] = 0.5
        if monday >= datetime.date(2027, 3, 22): checks["fitness-layers"] = 0.6
        if datetime.date(2027, 3, 22) <= monday < datetime.date(2027, 4, 5): checks["makemigrations-check"] = 19.0
        for c in range(rng.randint(150, 190)):
            day = monday + datetime.timedelta(days=rng.randint(0, 4))
            when = f"{day}T{rng.randint(9, 18):02d}:{rng.randint(0, 59):02d}"
            cold = rng.random() < 0.15
            for name, base in checks.items():
                ms = int(1000 * base * rng.lognormvariate(0, 0.35) * (1.8 if cold else 1.0))
                f.write(f"{when} commit={w:02d}{c:03d} check={name} ms={ms}\n")
