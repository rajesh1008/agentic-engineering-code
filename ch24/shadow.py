"""Matching core v2 in shadow (Listing 24.8). The 2016 engine decides; v2 runs on the same input and decides
nothing. A comparator explains each difference or queues it as unexplained, and a tenant becomes eligible for
cutover after four consecutive ISO weeks with no unexplained difference.
usage: python3 shadow.py [--one-snapshot] [--order string|integer]"""
import sys, copy, random, datetime, collections
import corpus, harness, spec_engine

SHADOW_FROM, SHADOW_TO = "2030-03-25", "2030-05-17"
WEEKS_CLEAN = 4

def shadow_cases():
    saved, corpus.END = corpus.END, datetime.date(2030, 5, 17)   # extend the synthetic archive through the shadow
    try:
        return [c for c in corpus.build() if SHADOW_FROM <= c["statement"]["date"] <= SHADOW_TO]
    finally:
        corpus.END = saved

def late_snapshot(case, rnd):
    """Operators teach the habits table during the day. v2 ran later and sometimes saw one habit more."""
    habits = dict(case["habits"])
    unknown = [l for l in case["statement"]["lines"] if l["payer_name"].startswith("UNKNOWN")]
    if unknown and rnd.random() < 0.35:
        habits[unknown[0]["payer_account"]] = sorted(case["customers"])[0]
    return habits

def decide(case, spec, habits=None):
    c = case if habits is None else dict(case, habits=habits)
    return {d["line"]: (d["action"], tuple(d["invoices"])) for d in spec_engine.match_statement(c, spec)}

def explain(line, legacy, v2, same_snapshot, fossil_calendar):
    """Each explanation reruns v2 with one known cause removed. Nothing left over means nobody understands it."""
    if same_snapshot[line] == legacy[line]:
        return "habits snapshot (timing)"
    if fossil_calendar[line] == legacy[line]:
        return "D-08 calendar (signed)"
    return "UNEXPLAINED"

def compare(cases, v2spec, one_snapshot, rnd):
    fossil = copy.deepcopy(v2spec); fossil["amount_only"]["calendar"] = "fossil-2019"
    queue, lines, weekly = [], collections.Counter(), collections.defaultdict(collections.Counter)
    for c in cases:
        legacy = {d["line"]: (d["action"], tuple(d["invoices"])) for d in harness.run_legacy(c)}
        v2 = decide(c, v2spec, None if one_snapshot else late_snapshot(c, rnd))
        same, fos = decide(c, v2spec), decide(c, fossil)
        t, day = c["statement"]["tenant"], c["statement"]["date"]
        wk = datetime.date.fromisoformat(day).isocalendar()[1]
        lines[t] += len(legacy); weekly[t][wk] += 0
        for line in legacy:
            if legacy[line] != v2[line]:
                why = explain(line, legacy, v2, same, fos)
                queue.append((day, t, line, why, legacy[line][0], v2[line][0]))
                weekly[t][wk] += why == "UNEXPLAINED"
    return queue, lines, weekly

def eligible_from(weeks):
    run = 0
    for wk in sorted(weeks):
        run = run + 1 if weeks[wk] == 0 else 0
        if run >= WEEKS_CLEAN:
            return wk
    return None

def main(one_snapshot=False, order="integer"):
    cases = shadow_cases()
    v2spec = spec_engine.load(); v2spec["amount_only"]["calendar"] = "full"; v2spec["invoice_order"] = order
    queue, lines, weekly = compare(cases, v2spec, one_snapshot, random.Random(830))
    print(f"shadow {SHADOW_FROM} to {SHADOW_TO}: {len(cases)} statements, {sum(lines.values())} lines; "
          f"habits snapshot: {'one, shared' if one_snapshot else 'read separately'}; v2 invoice order: {order}")
    print(f"differences queued: {len(queue)}")
    for why, n in collections.Counter(q[3] for q in queue).most_common():
        print(f"  {n:4d}  {why}")
    for q in queue:
        print(f"    {q[0]} {q[1]} {q[2]:7s} 2016={q[4]:9s} v2={q[5]:9s} {q[3]}")
    print("cutover eligibility (4 consecutive clean ISO weeks):")
    for t in sorted(lines):
        wk = eligible_from(weekly[t])
        print(f"  {t}  {lines[t]:3d} lines  unexplained {sum(weekly[t].values())}  "
              + (f"eligible after ISO week {wk}" if wk else "NOT eligible"))

if __name__ == "__main__":
    a = sys.argv[1:]
    main(one_snapshot="--one-snapshot" in a, order=a[a.index("--order") + 1] if "--order" in a else "integer")
