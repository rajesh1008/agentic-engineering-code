"""Replay a proposed spec change before making it (Chapter 16, Listing 16.9).

Each variant changes one or two of v1's constants and replays the fifteen nights of Listing 16.4.
Run: python3 whatif.py
"""
import depbot

VARIANTS = [
    ("v1 as running (batch 8, cap 2)", {}),
    ("batch 12", {"BATCH_MAX": 12}),
    ("cap 3 open PRs", {"WIP_CAP": 3}),
    ("batch 12 and cap 3", {"BATCH_MAX": 12, "WIP_CAP": 3}),
    ("budget £10 a night", {"NIGHT_BUDGET": 10.00}),
]

def replay(changes, nights=15):
    saved = {k: getattr(depbot, k) for k in changes}
    try:
        for k, v in changes.items(): setattr(depbot, k, v)
        rows, repo, feed = depbot.simulate("v1", nights)
    finally:
        for k, v in saved.items(): setattr(depbot, k, v)
    return {"merged": rows[-1]["pkgs_merged"], "cost": rows[-1]["total_cost"], "runs": sum(r["runs"] for r in rows),
            "wasted": rows[-1]["wasted_reviews"], "max_open": max(r["open_prs"] for r in rows),
            "security": rows[-1].get("security_merged_night")}

if __name__ == "__main__":
    print(f"{'variant':<32} merged  runs    cost  wasted  max open  urllib3")
    for name, ch in VARIANTS:
        r = replay(ch)
        print(f"{name:<32} {r['merged']:>6} {r['runs']:>5} {r['cost']:>7.2f} {r['wasted']:>7} {r['max_open']:>9}  night {r['security']}")
