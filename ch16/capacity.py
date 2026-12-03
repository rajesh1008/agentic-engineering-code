"""Does more review capacity rescue v0? (Chapter 16, Listing 16.5)

Replays the fifteen nights of Listing 16.4 under both specs with the daily review capacity
varied from 3 to 20 approvals, holding everything else fixed.
Run: python3 capacity.py
"""
import depbot

def run(version, slots, nights=15):
    saved = depbot.REVIEW_SLOTS
    depbot.REVIEW_SLOTS = slots
    try:
        rows, repo, feed = depbot.simulate(version, nights)
    finally:
        depbot.REVIEW_SLOTS = saved
    last = rows[-1]
    return {"merged": last["pkgs_merged"], "open": last["open_prs"], "wasted": last["wasted_reviews"],
            "cost": last["total_cost"], "runs": sum(r["runs"] for r in rows),
            "security": last.get("security_merged_night")}

if __name__ == "__main__":
    passable = len([r for r in depbot.releases(15) if r["how"] != "poison"])
    print(f"15 nights, {passable} passable releases; v0 and v1 as in Listing 16.4, review capacity varied\n")
    print("approvals/day | v0 merged  open  wasted   runs     cost  urllib3 | v1 merged  open  wasted  runs    cost  urllib3")
    for slots in (1, 2, 3, 4, 5, 8, 10, 15, 20):
        a, b = run("v0", slots), run("v1", slots)
        sec = lambda r: f"night {r['security']}" if r["security"] else "no"
        print(f"{slots:>13} | {a['merged']:>9} {a['open']:>5} {a['wasted']:>7} {a['runs']:>6} {a['cost']:>8.2f} {sec(a):>8}"
              f" | {b['merged']:>9} {b['open']:>5} {b['wasted']:>7} {b['runs']:>5} {b['cost']:>7.2f} {sec(b):>8}")
