"""Listing 27.9: a person on the loop, not in it. Three detectors over the egress proxy's nightly denial digest,
1 November to 3 December 2030 (33 nights, synthetic; the 3 December night carries the camtparse-ng host).
  volume     nightly count more than 3 standard deviations above the trailing 28 nights
  novelty    a destination host never denied before (history seeded with October's hosts)
  novelty+   a never-seen host whose domain is under 30 days old, from a run that installs or writes code
Illustrative; seeded. Standard library only."""
import random, statistics
from datetime import date, timedelta

KNOWN = [f"telemetry.pkg{i}.example" for i in range(24)] + [f"update-check.tool{i}.example" for i in range(9)]
START = date(2030, 11, 1)
NIGHTS = 33


def digest(seed=303):
    rnd = random.Random(seed)
    seen_pool = list(KNOWN)
    nights = []
    for d in range(NIGHTS):
        day = START + timedelta(days=d)
        n = max(10, round(rnd.gauss(31, 5)))
        rows = [dict(host=rnd.choice(seen_pool), run=rnd.choice(["deps-loop", "kbg-nightly", "ci", "docs-loop"]),
                     domain_age=rnd.randint(400, 6000)) for _ in range(n)]
        if day == date(2030, 11, 19):       # CI image rebuild: every job retried its update checks
            rows += [dict(host=rnd.choice(KNOWN), run="ci", domain_age=3000) for _ in range(29)]
        if d in (4, 11, 22, 27):            # an ordinary package adds a telemetry endpoint
            rows.append(dict(host=f"metrics.newpkg{d}.example", run=rnd.choice(["ci", "kbg-nightly"]),
                             domain_age=rnd.randint(900, 4000)))
        if day == date(2030, 12, 3):        # the night of PR #2988: same count as usual, one new host
            rows = rows[:35] + [dict(host="cdn-sync.camt-telemetry.example", run="deps-loop", domain_age=23),
                                dict(host="cdn-sync.camt-telemetry.example", run="ci", domain_age=23)]
        nights.append((day, rows))
    return nights


def detect(nights):
    hist, seen, flags = [], set(KNOWN), {"volume": [], "novelty": [], "novelty+": []}
    for day, rows in nights:
        n = len(rows)
        if len(hist) >= 7:
            w = hist[-28:]
            if n > statistics.mean(w) + 3 * statistics.pstdev(w):
                flags["volume"].append((day, f"{n} denials"))
        new = sorted({r["host"] for r in rows} - seen)
        if new:
            flags["novelty"].append((day, ", ".join(new)))
        hot = sorted({r["host"] for r in rows if r["host"] in new and r["domain_age"] < 30
                      and r["run"] in ("deps-loop", "kbg-nightly", "ci", "onboarding-chain")})
        if hot:
            flags["novelty+"].append((day, ", ".join(hot)))
        seen |= {r["host"] for r in rows}
        hist.append(n)
    return flags


def main():
    nights = digest()
    counts = [len(r) for _, r in nights]
    print(f"{NIGHTS} nights, denials per night: median {statistics.median(counts):.0f}, "
          f"min {min(counts)}, max {max(counts)}; 3 December: {counts[-1]}\n")
    for k, v in detect(nights).items():
        hit = any(d == date(2030, 12, 3) for d, _ in v)
        print(f"{k:9} flagged {len(v):>2} night(s); 3 December {'FLAGGED' if hit else 'missed'}")
        for d, why in v:
            print(f"            {d:%a %d %b}  {why}")


if __name__ == "__main__":
    main()
