"""Listing 19.6: a factory simulator. Work items flow through intake (contract), build (agent session + CI, 50-110 min, 3 slots, 24/7),
verify (attestations), review (people, working hours only) and merge, then a 06:00 reconciliation sensor.
Four placements of the humans are compared on the same arrivals (common random numbers, seed 19).
Every rate below is an ASSUMPTION, printed with the output; nothing is measured. Run: python3 factory_sim.py"""
import random, statistics

WEEKS, SLOTS, ARRIVALS_PER_WEEK = 12, 3, 30
MIX = [("new_files", 0.60), ("shared", 0.30), ("dependency", 0.10)]
P_DEFECT = {"new_files": 0.04, "shared": 0.20, "dependency": 0.06}   # defects the unit tests do not see
P_DEFECT_NO_CONTRACT = 0.10                                          # extra, when nobody signs the contract
P_ATTEST = {"new_files": 0.50, "shared": 0.80, "dependency": 0.30}   # reconciliation/attestation catch rate
P_REVIEW, P_SENSOR, REWORK_FIX = 0.60, 0.90, 0.70
REVIEW_MIN, SAMPLE_MIN, INTAKE_MIN, ATTEST_MIN = 20, 8, 6, 9
REVIEW_BUDGET = 2 * 75           # reviewer-minutes per working day (two people, 75 minutes each)
SAMPLE_RATE = 0.10               # lights-on: share of dark merges a person samples next morning

PLACEMENTS = {
    "A attended":           dict(contract=True,  attest=False, review="all"),
    "B dark (plan)":        dict(contract=True,  attest=False, review="none"),
    "C lights-on":          dict(contract=True,  attest=True,  review="gated"),
    "D lights-on, no sign": dict(contract=False, attest=True,  review="gated"),
}
DAY = 24 * 60


def working(t):          # Mon-Fri, 09:30-17:30
    d, m = divmod(t, DAY)
    return d % 7 < 5 and 570 <= m < 1050


def arrivals(rng):
    items, t = [], 0
    while t < WEEKS * 7 * DAY:
        t += int(rng.expovariate(ARRIVALS_PER_WEEK / (5 * 9 * 60)))   # contracts drafted in the working day
        d, m = divmod(t, DAY)
        if d % 7 >= 5 or not (540 <= m < 1080):
            continue
        r, acc = rng.random(), 0
        for k, p in MIX:
            acc += p
            if r < acc: break
        items.append({"arr": t, "kind": k, "u": [rng.random() for _ in range(12)], "dur": rng.randint(50, 110)})
    return items


def run(cfg, items):
    q_intake, q_build, q_review = [], [], []
    slots = [0] * SLOTS                         # time each slot frees
    in_build = []                               # (done_at, item)
    merged, escapes, exposure_h, human_min = [], 0, 0.0, 0
    budget, last_day = 0, -1
    pending = sorted(items, key=lambda x: x["arr"])
    for it in pending:
        it.update(state="new", defect=False, ui=0, reworks=0)

    def u(it):
        it["ui"] += 1
        return it["u"][(it["ui"] - 1) % 12]

    i = 0
    for t in range(WEEKS * 7 * DAY + 14 * DAY):
        d = t // DAY
        if d != last_day:
            budget, last_day = (REVIEW_BUDGET if d % 7 < 5 else 0), d
        while i < len(pending) and pending[i]["arr"] <= t:
            it = pending[i]; i += 1
            (q_intake if cfg["contract"] else q_build).append(it)
        if working(t) and q_intake and budget >= INTAKE_MIN:
            it = q_intake.pop(0); budget -= INTAKE_MIN; human_min += INTAKE_MIN; q_build.append(it)
        for s in range(SLOTS):
            if slots[s] <= t and q_build:
                it = q_build.pop(0)
                if it["reworks"] == 0:
                    p = P_DEFECT[it["kind"]] + (0 if cfg["contract"] else P_DEFECT_NO_CONTRACT)
                    it["defect"] = u(it) < p
                elif it["defect"] and u(it) < REWORK_FIX:
                    it["defect"] = False
                done = t + it["dur"] + (ATTEST_MIN if cfg["attest"] else 0)
                slots[s] = done; in_build.append((done, it))
        for pair in [x for x in in_build if x[0] <= t]:
            in_build.remove(pair); it = pair[1]
            if cfg["attest"] and it["defect"] and u(it) < P_ATTEST[it["kind"]]:
                if it["reworks"] < 1:
                    it["reworks"] += 1; q_build.append(it); continue
                q_review.append((it, REVIEW_MIN)); continue
            if cfg["review"] == "all" or (cfg["review"] == "gated" and it["kind"] != "new_files"):
                q_review.append((it, REVIEW_MIN))
            else:
                it["merged"] = t; merged.append(it)
                if cfg["review"] == "gated" and u(it) < SAMPLE_RATE:
                    q_review.append((it, SAMPLE_MIN))     # a morning sample of a dark merge
        if working(t) and q_review and budget >= q_review[0][1]:
            it, cost = q_review.pop(0); budget -= cost; human_min += cost
            if "merged" in it:                            # sampled after the fact: a sensor, not a gate
                if it["defect"] and u(it) < P_REVIEW:
                    it["caught_by_sample"] = t
                continue
            if it["defect"] and u(it) < P_REVIEW:
                it["reworks"] += 1; q_build.append(it)
            else:
                it["merged"] = t; merged.append(it)
    horizon = WEEKS * 7 * DAY
    done = [x for x in merged if x["merged"] < horizon]
    for it in done:
        if it["defect"]:
            escapes += 1
            m = it["merged"]; nxt = (m // DAY + 1) * DAY + 360
            while u(it) >= P_SENSOR and nxt < horizon + 14 * DAY:
                nxt += DAY
            caught = min(nxt, it.get("caught_by_sample", nxt))
            exposure_h += (caught - m) / 60
    lead = sorted((x["merged"] - x["arr"]) / 60 for x in done)
    q = statistics.quantiles(lead, n=10)
    waiting = len([x for x in items if x["arr"] < horizon]) - len(done)
    return dict(merged_wk=len(done) / WEEKS, p50=statistics.median(lead), p90=q[8], escapes=escapes,
                per100=100 * escapes / len(done), exposure=exposure_h, human_wk=human_min / WEEKS, waiting=waiting)


if __name__ == "__main__":
    rng = random.Random(19)
    base = arrivals(rng)
    n = len([x for x in base if x["arr"] < WEEKS * 7 * DAY])
    print(f"arrivals drawn: {n} contracts in {WEEKS} weeks ({n / WEEKS:.1f}/week), the same list for every placement")
    print(f"assumptions: {WEEKS} weeks, {ARRIVALS_PER_WEEK} contracts/week, {SLOTS} agent slots 24/7, mix {dict(MIX)}")
    print(f"  hidden-defect rate {P_DEFECT} (+{P_DEFECT_NO_CONTRACT} unsigned), attestation catch {P_ATTEST}")
    print(f"  review catch {P_REVIEW}, review {REVIEW_MIN} min, sample {SAMPLE_MIN} min at {SAMPLE_RATE:.0%}, "
          f"reviewer budget {REVIEW_BUDGET} min/working day, 06:00 sensor catch {P_SENSOR}\n")
    print(f"{'placement':<22}{'merged/wk':>10}{'lead p50 h':>12}{'lead p90 h':>12}{'escapes':>9}{'/100':>7}"
          f"{'exposure h':>12}{'human min/wk':>14}{'waiting':>9}")
    for name, cfg in PLACEMENTS.items():
        items = [dict(x, u=list(x["u"])) for x in base]
        r = run(cfg, items)
        print(f"{name:<22}{r['merged_wk']:>10.1f}{r['p50']:>12.1f}{r['p90']:>12.1f}{r['escapes']:>9}{r['per100']:>7.1f}"
              f"{r['exposure']:>12.0f}{r['human_wk']:>14.0f}{r['waiting']:>9}")
