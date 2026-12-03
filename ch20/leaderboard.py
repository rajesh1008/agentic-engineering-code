"""Listing 20.5: re-read a public leaderboard with its intervals and its cost column.

Data: the Terminal-Bench 4.1 leaderboard as published at tbench.ai and fetched on 30 November 2026
(data/terminal_bench_4_1_snapshot.csv; 54 rows; cost is the site's total run cost, rounded to $0.1k, so a few rows
read $0). The site prints "rate +/- x"; this lab treats x as the half-width of a 95% interval, which is an
assumption about the site's convention, and says so. No other numbers are invented here.
usage: python3 leaderboard.py"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    rows = []
    with open(os.path.join(HERE, "data", "terminal_bench_4_1_snapshot.csv")) as f:
        for r in csv.DictReader(f):
            r["rate"], r["pm"] = float(r["rate"]), float(r["pm"])
            r["cost"] = float(r["cost_usd"]) if r["cost_usd"] else None
            r["name"] = f"{r['model']} ({r['effort']}) / {r['agent']}"
            rows.append(r)
    return rows


def pareto(rows):
    """Rows no other row beats on both rate and cost (cheaper or equal AND higher rate)."""
    priced = [r for r in rows if r["cost"] is not None]
    front = []
    for r in sorted(priced, key=lambda r: (r["cost"], -r["rate"])):
        if not front or r["rate"] > front[-1]["rate"]:
            front.append(r)
    return front


if __name__ == "__main__":
    rows = load()
    top = rows[0]
    print(f"{len(rows)} entries; #1 {top['name']} {top['rate']}% +/- {top['pm']}\n")
    tied = [r for r in rows if r["rate"] + r["pm"] >= top["rate"] - top["pm"]]
    print(f"entries whose interval overlaps #1's ({top['rate'] - top['pm']:.1f}-{top['rate'] + top['pm']:.1f}%): {len(tied)}")
    for r in tied:
        print(f"  #{r['rank']:>2} {r['name']:52} {r['rate']:5.1f} +/- {r['pm']:.1f}  ${r['cost']:>7,.0f}")
    second = [r for r in rows if r["rank"] == "2"]
    a, b = sorted(second, key=lambda r: r["cost"])
    print(f"\njoint #2 at {a['rate']}%: {a['name']} ${a['cost']:,.0f} vs {b['name']} ${b['cost']:,.0f} "
          f"({b['cost'] / a['cost']:.1f}x the cost, {float(b['tokens_b']) / float(a['tokens_b']):.1f}x the tokens)")
    lo2 = a["rate"] - min(a["pm"], b["pm"])
    near2 = [r for r in rows if r["rate"] + r["pm"] >= lo2 and r["rank"] != "1"]
    print(f"entries whose interval reaches joint #2's ({lo2:.1f}%): {len(near2)}, published ranks 2 to {near2[-1]['rank']}")
    print("\ncost-rate frontier (nothing on the board is both cheaper and better):")
    for r in pareto(rows):
        print(f"  ${r['cost']:>7,.0f}  {r['rate']:5.1f}%  #{r['rank']:>2} {r['name']}")
    in_top10 = rows[:10]
    print("\ntop 10 by published rank, with dollars per percentage point resolved:")
    for r in in_top10:
        print(f"  #{r['rank']:>2} {r['name']:52} {r['rate']:5.1f}%  ${r['cost'] / r['rate']:6.0f}/pt")
    harness = [r for r in rows if r["agent"] == "Claude Code" and not r["model"].startswith(("Opus", "Sonnet", "Haiku", "Fable"))]
    third = [r for r in rows if r["agent"].lower().startswith("mini-swe-agent")]
    print(f"\nentries running another lab's model inside Claude Code: {len(harness)} "
          f"(e.g. {harness[0]['name']}, {harness[0]['rate']}%); entries on the open mini-swe-agent harness: {len(third)}")
