"""Listing 17.10: kbg's morning report, and the drift rule that reads twelve of them.

Part 1 runs the durable runner of Listing 17.3 (no crash) into work_morning/ and builds the report a person reads at
09:00 from the event log alone: cost per item, status, PR, poison flags, spend against the run ceiling.
Part 2 applies Johnson's 'cost is a sensor' idea (Harness Engineering, Ch 40) to twelve weeks of cost per finished
item. The weekly series is ILLUSTRATIVE (May-Aug 2028 in the fictional case). Rule: baseline = median of the first
four weeks; flag when two weeks running sit more than 25% above it, before anything is visibly broken.
Writes drift_out.json (Figure 17.4). Run: python3 morning_report.py"""
import json, os, shutil, statistics, subprocess, sys

RUN_CAP, POISON, WARN_AT = 40.00, 3.0, 0.8

def morning(d="work_morning"):
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    subprocess.run([sys.executable, "kbg.py", "run", "durable", d], check=True, capture_output=True, text=True)
    with open(f"{d}/events.jsonl") as f:
        ev = [json.loads(l) for l in f]
    cost, status, pr = {}, {}, {}
    for e in ev:
        if e["type"] == "cost": cost[e["item"]] = cost.get(e["item"], 0) + e["gbp"]
        if e["type"] == "item_failed": status[e["item"]] = "dead letter"
        if e["type"] == "step" and e["step"] == "open_pr": pr[e["item"]] = e["pr"]
        if e["type"] == "step" and e["step"] == "comment": status.setdefault(e["item"], "PR open")
    med = statistics.median(cost.values()); total = sum(cost.values())
    print("kbg morning report, KES-1204 slice C (from events.jsonl only)")
    print(f"  {'item':<22} {'£':>6} {'x median':>8}  {'status':<12} {'PR':>4}  flag")
    for n, c in sorted(cost.items(), key=lambda kv: -kv[1]):
        flag = "POISON: needs a person" if c > POISON * med else ""
        print(f"  {n:<22} {c:>6.2f} {c / med:>8.1f}  {status.get(n, '?'):<12} {('#' + str(pr[n])) if n in pr else '-':>4}  {flag}")
    finished = [n for n in cost if status.get(n) == "PR open"]
    print(f"  spent £{total:.2f} of £{RUN_CAP:.2f} ({total / RUN_CAP:.0%}; alert at {WARN_AT:.0%}); "
          f"{len(finished)} finished, {sum(1 for s in status.values() if s == 'dead letter')} dead letter; "
          f"cost per finished item £{total / len(finished):.2f} (dead letter included)")
    return total / len(finished)

# Part 2: weekly cost per finished kbg item (illustrative), weeks starting Mondays 2028
WEEKS = ["1 May", "8 May", "15 May", "22 May", "29 May", "5 Jun", "12 Jun", "19 Jun", "26 Jun", "3 Jul", "10 Jul", "17 Jul"]
COST = [3.31, 3.18, 3.40, 3.26, 3.47, 3.71, 3.95, 4.21, 4.38, 3.52, 3.29, 3.34]
TURNS = [21, 20, 22, 21, 22, 24, 26, 28, 29, 22, 21, 21]          # mean turns per finished item

def drift():
    base = statistics.median(COST[:4]); limit = 1.25 * base; flagged = None; over = 0
    print(f"\nweekly cost per finished item (illustrative); baseline £{base:.2f} = median of weeks 1-4; flag at £{limit:.2f}, two weeks running")
    print(f"  {'week of':<8} {'£/item':>6} {'turns':>5}  note")
    for i, (w, c, t) in enumerate(zip(WEEKS, COST, TURNS)):
        over = over + 1 if c > limit else 0
        note = ""
        if over == 2 and flagged is None: flagged = i; note = "FLAG: drift, look upstream"
        elif c > limit: note = "above limit"
        elif i > 0 and c > 1.10 * base: note = "rising, under the limit"
        print(f"  {w:<8} {c:>6.2f} {t:>5}  {note}")
    first_rise = next(i for i, c in enumerate(COST) if c > 1.10 * base)
    print(f"  first week above +10%: {WEEKS[first_rise]}; flagged: week of {WEEKS[flagged]}; "
          f"weeks of drift before the flag: {flagged - first_rise}")
    with open("drift_out.json", "w") as f:
        json.dump({"weeks": WEEKS, "cost": COST, "turns": TURNS, "base": base, "limit": limit, "flagged": flagged}, f, indent=1)

if __name__ == "__main__":
    morning(); drift()
