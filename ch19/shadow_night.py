"""Listing 19.1: replay the shadow night under two policies.
'plan'      = Meera's proposal: when CI is green, merge and deploy; nobody looks until 07:00.
'lights-on' = the same inner cycle, but gates refuse before anything merges (Johnson Ch 57: sensors report, gates refuse).
Run: python3 shadow_night.py"""
from night import ITEMS, RUNNERS, POLICY, START, END
from factory import gates_for


def mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return (h * 60 + m) if h >= 12 else (h * 60 + m + 24 * 60)


def hhmm(t):
    t %= 24 * 60
    return f"{t // 60:02d}:{t % 60:02d}"


def schedule(policy):
    free = {r: mins(START) for r in RUNNERS}
    rows, held = [], {r: 0 for r in RUNNERS}
    queue = list(ITEMS)
    while queue:
        it = queue.pop(0)
        r = it["runner"]
        t0 = free[r]
        if policy == "lights-on" and RUNNERS[r]["sandbox"] != POLICY["sandbox_profile"]:
            rows.append((it, t0, t0, "refused at start; requeued to a sandboxed runner", gates_for(it, RUNNERS, POLICY)))
            ok = [x for x in RUNNERS if RUNNERS[x]["sandbox"] == POLICY["sandbox_profile"]]
            target = min(ok, key=lambda x: free[x] if free[x] < mins(END) - 60 else 10**9)
            moved = dict(it, runner=target, **it.get("in_sandbox", {}))
            moved["id"] = it["id"] + "'"
            queue.append(moved)                        # fail closed; the work moves, the risk does not
            continue
        t1 = t0 + it["session_min"]
        if it.get("interrupt"):
            outcome, t_end = "blocked on interrupt", t1
        elif it.get("hung_call_s"):
            if policy == "plan":
                t_end, outcome = mins(END), "slot held until 07:00"
            else:
                t_end = t1 + it["ci_min"] + (POLICY["external_call_timeout_s"] * POLICY["max_attempts"]) // 60
                outcome = "dead letter after 3 timeouts"
        else:
            t_end = t1 + it["ci_min"]
            if policy == "plan":
                outcome = "merged + deployed" if it["ci_green"] else "red"
            else:
                g = gates_for(it, RUNNERS, POLICY)
                refused = [x for x in g if x[1] == "refuse"]
                outcome = "merged dark (shadow feed)" if not refused else "to morning verdict: " + ", ".join(x[0] for x in refused)
        held[r] += t_end - t0
        free[r] = t_end
        rows.append((it, t0, t_end, outcome, gates_for(it, RUNNERS, POLICY) if policy == "lights-on" else []))
    return rows, held


def report(policy):
    rows, held = schedule(policy)
    print(f"== policy: {policy}")
    for it, t0, t1, outcome, g in rows:
        print(f"  {it['id']:<10} {it['runner']:<12} {hhmm(t0)}-{hhmm(t1)}  {outcome}")
        for gate, verdict, why in g:
            if verdict != "pass":
                print(f"  {'':10} {'':12} {'':11}  gate {gate}: {verdict.upper()} ({why})")
    shipped = [it for it, *_ , outcome, g in rows if outcome.startswith("merged")]
    harmed = []
    for it in shipped:
        if policy == "plan" and it.get("harm"):
            harmed += [(t, c, n) for t, c, n in it["harm"]["feed_pulls"]]
    breaches = [it["id"] for it in shipped if it.get("new_dependency")]
    spend = sum(it["cost"] for it, t0, t1, outcome, g in rows if not outcome.startswith("refused"))
    waiting = [it["id"] for it, *_, outcome, g in rows if outcome.startswith(("to morning", "blocked", "dead"))]
    print(f"  merged by 07:00: {len(shipped)}   policy breaches merged: {len(breaches)} {breaches if breaches else ''}")
    print(f"  statement lines posted with swapped dates before the 06:00 sensor: {sum(n for _, _, n in harmed)}"
          + (f" ({', '.join(sorted(set(c for _, c, _ in harmed)))})" if harmed else ""))
    if policy == "lights-on":
        print(f"  waiting for people at 07:00: {len(waiting)} {waiting}")
    print(f"  slot-hours used: " + ", ".join(f"{r} {h / 60:.1f}" for r, h in held.items()) + f"   spend GBP {spend:.2f}")
    print()


if __name__ == "__main__":
    print(f"shadow night {START} Wed 11 Oct -> {END} Thu 12 Oct 2028, {len(ITEMS)} items, {len(RUNNERS)} runners\n")
    report("plan")
    report("lights-on")
