"""The board's numbers, computed from pull-request records.

Reads a CSV export (one row per pull request) or, with no argument, generates an
illustrative month for the fictional Kestrel Ledger (October 2026, seeded).
Times are in working days from the start of the month (8-hour days).
Stdlib only.  Run:  python3 board_metrics.py [prs.csv]
"""
import csv, random, statistics, sys

FIELDS = ["id", "area", "author", "opened", "first_review", "merged", "deployed",
          "review_hours", "rounds", "reverted", "hotfix"]
RELEASES = [d + 0.99 for d in range(0, 40) if d % 5 in (1, 3)]   # Tuesday and Thursday, end of day
# area: (people who may review it, review hours each per working day)
REVIEWERS = {"money path": (2, 4.0), "application": (5, 2.0), "docs and config": (7, 1.0)}


def next_release(t):
    return next(r for r in RELEASES if r >= t)


def sample(days=22, seed=1026):
    """Illustrative October: WIP limit, gates and the evidence template in place."""
    rng, rows, i = random.Random(seed), [], 0
    mix = [("money path", 0.18, 0.55, 0.8), ("application", 0.47, 0.30, 0.6),
           ("docs and config", 0.35, 0.15, 0.2)]          # area, share, mean wait (d), review h
    for day in range(days):
        for _ in range(rng.choice([22, 23, 24, 25])):
            area, _, wait, hrs = rng.choices(mix, weights=[m[1] for m in mix])[0]
            i += 1
            opened = day + rng.random() * 0.9
            first = opened + rng.expovariate(1 / wait)
            rounds = 1 + (rng.random() < {"money path": 0.35, "application": 0.2}.get(area, 0.05))
            merged = first + (rounds - 1) * rng.uniform(0.2, 0.8) + 0.05
            author = "agent" if rng.random() < 0.68 else "human"
            reverted = rng.random() < (0.012 if area != "docs and config" else 0.002)
            rows.append(dict(id=f"PR-{1300 + i}", area=area, author=author, opened=opened,
                             first_review=first, merged=merged if merged < days else "",
                             deployed=next_release(merged) if merged < days and next_release(merged) < days else "",
                             review_hours=round(hrs * rng.uniform(0.6, 1.5) * rounds, 2), rounds=rounds,
                             reverted=int(reverted), hotfix=int(reverted and rng.random() < 0.5)))
    return rows


def load(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("opened", "first_review", "merged", "deployed", "review_hours"):
            r[k] = float(r[k]) if r[k] not in ("", None) else ""
        for k in ("rounds", "reverted", "hotfix"):
            r[k] = int(r[k])
    return rows


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def metrics(rows, days):
    end = days
    merged = [r for r in rows if r["merged"] != ""]
    deployed = [r for r in rows if r["deployed"] != ""]
    lead = [r["deployed"] - r["opened"] for r in deployed]
    open_end = [r for r in rows if r["merged"] == ""]
    waiting2 = [r for r in open_end if r["first_review"] == "" or r["first_review"] > end
                if end - r["opened"] > 2]
    # time-averaged number open (L) by sampling every tenth of a day
    grid = [k / 10 for k in range(days * 10)]
    L = statistics.mean(sum(1 for r in rows if r["opened"] <= t and (r["merged"] == "" or r["merged"] > t))
                        for t in grid)
    lam = len(merged) / days
    W = statistics.mean(r["merged"] - r["opened"] for r in merged)
    out = {
        "opened per week": len(rows) / days * 5,
        "merged per week": len(merged) / days * 5,
        "lead time p50, open to production (d)": pct(lead, 0.5),
        "lead time p90, open to production (d)": pct(lead, 0.9),
        "open at month end": len(open_end),
        "waiting > 2 days for first review": len(waiting2),
        "first-review wait p50, money path (d)": pct([r["first_review"] - r["opened"] for r in rows
                                                      if r["area"] == "money path"], 0.5),
    }
    for area, (n, h) in REVIEWERS.items():
        hrs = sum(r["review_hours"] for r in rows if r["area"] == area)
        out[f"review utilisation, {area}"] = hrs / (n * h * days)
    deploys = sorted({r["deployed"] for r in deployed})
    bad = {r["deployed"] for r in deployed if r["reverted"]}
    out["revert rate per deployed change"] = sum(r["reverted"] for r in deployed) / len(deployed)
    out["changes per deployment"] = len(deployed) / len(deploys)
    out["change fail rate (deploys needing a revert)"] = len(bad) / len(deploys)
    out["rework rate (unplanned hotfix deploys / all deploys)"] = (
        sum(r["hotfix"] for r in deployed) / (len(deploys) + sum(r["hotfix"] for r in deployed)))
    out["Little's law: L measured"] = L
    out["Little's law: lambda x W"] = lam * W
    return out


def show(m):
    for k, v in m.items():
        if "rate" in k or "utilisation" in k:
            print(f"  {k:<52}{v:>8.1%}")
        elif isinstance(v, float) and v < 100 and ("(d)" in k or "Little" in k or "per deployment" in k):
            print(f"  {k:<52}{v:>8.2f}")
        else:
            print(f"  {k:<52}{v:>8.0f}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        rows = load(sys.argv[1])
        days = int(max(r["opened"] for r in rows)) + 1
        print(f"{sys.argv[1]}: {len(rows)} pull requests over {days} working days")
    else:
        rows, days = sample(), 22
        print(f"Illustrative Kestrel month (October 2026): {len(rows)} pull requests, {days} working days")
        with open("october_2026_sample.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
    show(metrics(rows, days))
