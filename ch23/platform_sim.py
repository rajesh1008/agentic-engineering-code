"""platform_sim.py - Tuesday 13 November 2029 on Kestrel's new cluster, replayed (Chapter 23, Listing 23.5).

SYNTHETIC. No model is called. A one-second discrete simulation, 09:00-13:00, of the kloop agents (dispute desk,
support agent), kflow nodes and the A2A edge sharing Kestrel's reserved share of one vendor account, through a
38-minute vendor degradation (09:52-10:30). Every constant is in ASSUME; every random draw is seeded, and arrivals
are drawn once and shared by all configurations (common random numbers), so configurations differ only in policy.

AS_DEPLOYED is the cluster as lifted and shifted in October: three retry layers (vendor SDK, kloop, kflow) with fixed
waits, an autoscaler on in-flight sessions, kflow's tick as a CronJob that may overlap itself (the VM's flock was not
carried over), an operator "Retry draft" button that starts a second run, a synchronous A2A intake, and no effect
keys outside the Chapter 18 onboarding nodes. FIXED is the December design. Intermediate configs switch one thing.
"""
import math
import random
import sys
import zlib
from collections import defaultdict, deque
from dataclasses import dataclass, field, replace

from resilience import CircuitBreaker, RetryBudget, backoff

ASSUME = dict(
    start=9 * 3600, end=13 * 3600, degr_from=9 * 3600 + 52 * 60, degr_to=10 * 3600 + 30 * 60,
    capacity_per_s=2.0,        # Kestrel's reserved share, in model calls/s (~6,500 uncached tokens per call)
    gateway_rate=1.8,          # what the December gateway lets through per second (90% of the reserved share)
    degr_capacity_per_s=0.3, burst=6, lat_median=5.0, lat_sigma=0.5, degr_lat_median=25.0, degr_err=0.55, err_after=3.0,
    client_timeout=60.0, session_bound=25 * 60, gbp_per_admitted=0.02,
    arrivals_per_min=dict(support=2.0, desk=0.4, kflow=0.3, a2a=0.06), calls=dict(support=4, desk=12, kflow=6),
    credit_note_share=0.12, notify_share=0.2, partner_timeout=30.0, partner_retries=3,
    operator_retry_after=600, operator_retry_p_per_min=0.25, dup_note_approved_p=0.6,
)


@dataclass(frozen=True)
class Policy:
    name: str
    layers: tuple = ((3, "sdk"), (3, "kloop"))      # attempts per layer for kloop sessions; kflow adds 4 more
    jitter: bool = False
    budget: bool = False
    breaker: bool = False
    park: bool = False              # on dependency failure, keep progress and resume, instead of failing the run
    admission: int = 0              # max active sessions (0 = only the pods' slot count)
    hpa_inflight: bool = True       # autoscale on in-flight sessions, 3..10 pods x 12 slots
    tick_lease: bool = False        # kflow scheduler holds a lease: ticks never overlap
    retry_attaches: bool = False    # "Retry draft" attaches to the live run
    a2a_async: bool = False         # A2A accepts, stores and returns a task at once; dedupes partner retries
    effect_keys: bool = False       # every effect keyed by business identity
    gateway_queue: bool = False     # wait for a gateway permit instead of sending into a 429
    drain: tuple = ()               # (scale to 0 at, back to 3 at): what Rahul did by hand


AS_DEPLOYED = Policy("as deployed (13 Nov)")
NO_DRAIN = AS_DEPLOYED
JITTER = replace(NO_DRAIN, name="+ jitter on every wait", jitter=True)
ONE_LAYER = replace(JITTER, name="+ one retry layer, budget", layers=((4, "kloop"),), budget=True)
BREAKER = replace(ONE_LAYER, name="+ breaker, park and resume", breaker=True, park=True)
FIXED = replace(BREAKER, name="December design (all changes)", admission=16, gateway_queue=True, hpa_inflight=False, tick_lease=True,
                retry_attaches=True, a2a_async=True, effect_keys=True)
ADMIT_ONLY = replace(NO_DRAIN, name="as deployed + admission 16 only", admission=16, hpa_inflight=False)
CONFIGS = [AS_DEPLOYED, JITTER, ONE_LAYER, BREAKER, ADMIT_ONLY, FIXED]


@dataclass
class Session:
    sid: int
    kind: str
    unit: str
    calls_left: int
    created: float
    run: int = 0
    state: str = "queued"           # queued, ready, waiting, parked, done, failed
    t_next: float = 0.0
    attempt: int = 0                # attempts on the current logical call
    active_since: float = 0.0
    active_time: float = 0.0
    outcome: tuple = None
    spent: float = 0.0
    prio: int = 1
    permit: bool = False


def arrivals(seed=13):
    """Units of work arriving 09:00-13:00, drawn once (common random numbers)."""
    rng, out = random.Random(seed), []
    for kind, per_min in ASSUME["arrivals_per_min"].items():
        t = ASSUME["start"]
        while True:
            t += rng.expovariate(per_min / 60)
            if t >= ASSUME["end"] - 1800:
                break
            out.append((int(t), kind))
    out.sort()
    return [(t, k, f"{k}-{i:04d}") for i, (t, k) in enumerate(out)]


def simulate(p, seed=13, trace=None):
    A = ASSUME
    rng = random.Random(seed * 7919 + 1)
    arr = deque(arrivals(seed))
    clock = [0.0]
    breaker = CircuitBreaker("vendor", window=60, min_calls=10, clock=lambda: clock[0],
                             on_change=(lambda t, n, a, b, why: trace is not None and trace.append((t, f"breaker {a} -> {b} ({why})"))))
    budget = RetryBudget(ratio=0.1, floor=5, window=60, clock=lambda: clock[0])
    sessions, queue, parked = [], [], deque()
    pods, pods_pending, tokens, gw = 3, [], A["burst"], A["burst"]
    m = defaultdict(float)
    per_min = defaultdict(lambda: defaultdict(float))
    effects = defaultdict(int)
    kflow_pending, kflow_claimed, ticks = {}, set(), []
    partner = []                     # (time, unit, tries) A2A calls waiting on a synchronous intake
    unit_live = defaultdict(int)
    note_amount = {}
    unit_arrival, unit_closed = {}, {}
    sid = [0]

    def new_session(kind, unit, now, run=0):
        sid[0] += 1
        calls = A["calls"]["desk" if kind == "a2a" else kind]
        s = Session(sid[0], kind, unit, calls, now, run=run, prio={"desk": 0, "a2a": 0, "support": 1, "kflow": 2}[kind])
        sessions.append(s); queue.append(s); unit_live[unit] += 1; m[f"started_{kind}"] += 1
        return s

    def layered_wait(n, kind):
        """Old: retries at every layer, fixed waits; returns wait before attempt n+1 or None if exhausted."""
        layers = list(p.layers) + ([(4, "kflow")] if kind == "kflow" and len(p.layers) > 1 else [])
        total = math.prod(a for a, _ in layers)
        if n >= total:
            return None
        if len(layers) == 1:
            return backoff(n, 1.0, 30.0, "full", rng) if p.jitter else 2.0
        waits = {"sdk": 0.5 * 2 ** ((n - 1) % 3 if n % 3 else 0), "kloop": 2.0, "kflow": 5.0}
        name = "sdk" if n % 3 else ("kloop" if (n // 3) % 3 else "kflow")
        w = waits[name] if name != "sdk" else [0.5, 1.0][(n % 3) - 1]
        return rng.uniform(0, 2 * w) if p.jitter else w

    def fail(s, now, why):
        s.state = "failed"; unit_live[s.unit] -= 1; m["failed_" + why] += 1; m["wasted_gbp"] += s.spent
        per_min[int(now // 60)]["runs_failed"] += 1
        if s.kind in ("desk", "a2a") and rng.random() < 0.9:
            redo.append((now + 120, s))
        elif s.kind == "support" and rng.random() < 0.5:
            redo.append((now + 60, s))
        elif s.kind == "support" or s.kind in ("desk", "a2a"):
            if unit_live[s.unit] == 0 and s.unit not in unit_closed:
                unit_closed[s.unit] = ("abandoned", now); m["abandoned_" + s.kind] += 1
        elif s.kind == "kflow":
            kflow_pending[s.unit] = now; kflow_claimed.discard(s.unit)

    def finish(s, now):
        s.state = "done"; unit_live[s.unit] -= 1; m[f"done_{s.kind}"] += 1
        unit_closed.setdefault(s.unit, ("done", now))
        if s.kind in ("desk", "a2a"):
            m["desk_minutes_sum"] += (now - s.created) / 60; m["desk_n"] += 1
            per_min[int(now // 60)]["desk_minutes"] = max(per_min[int(now // 60)]["desk_minutes"], (now - s.created) / 60)
            effects[("email", s.unit)] += 1
            r = random.Random(zlib.crc32(s.unit.encode()) + seed)
            if r.random() < A["credit_note_share"]:
                note_amount[s.unit] = round(r.uniform(120, 2400), 2)
                effects[("credit_note", s.unit)] += 1
        elif s.kind == "kflow":
            kflow_claimed.discard(s.unit)
            r = random.Random(zlib.crc32(s.unit.encode()) + seed)
            effects[("notify" if r.random() < A["notify_share"] else "keyed_node", s.unit)] += 1

    redo = []
    for now in range(A["start"], A["end"]):
        clock[0] = float(now)
        degraded = A["degr_from"] <= now < A["degr_to"]
        minute = now // 60
        # manual drain
        if p.drain and now == p.drain[0]:
            for s in sessions:
                if s.state in ("ready", "waiting", "queued"):
                    s.active_time = 0
                    if s.state != "queued":
                        fail(s, now, "drain")
                    if s in queue:
                        pass
            pods = 0; pods_pending.clear()
        if p.drain and now == p.drain[1]:
            pods = 3
        # arrivals
        while arr and arr[0][0] <= now:
            t, kind, unit = arr.popleft()
            unit_arrival[unit] = now
            if kind == "kflow":
                kflow_pending[unit] = now
            elif kind == "a2a":
                if p.a2a_async:
                    new_session("a2a", unit, now)
                else:
                    partner.append((now, unit, 0)); m["a2a_requests"] += 1
                    new_session("a2a", unit, now)
            else:
                new_session(kind, unit, now)
        # partner retries on a synchronous intake: each retry is a new message id, so a new dispute
        if not p.a2a_async:
            keep = []
            for t0, unit, tries in partner:
                live = [s for s in sessions if s.unit == unit and s.state not in ("done", "failed")]
                first_call_done = any(s.calls_left < A["calls"]["desk"] for s in sessions if s.unit == unit)
                if first_call_done:
                    continue
                if now - t0 >= A["partner_timeout"] and tries < A["partner_retries"]:
                    m["a2a_dup_disputes"] += 1
                    new_session("a2a", unit + f"/r{tries + 1}", now)
                    keep.append((now + 10, unit, tries + 1))
                elif tries < A["partner_retries"]:
                    keep.append((t0, unit, tries))
            partner = keep
        # operator redo and "Retry draft"
        for item in [x for x in redo if x[0] <= now]:
            redo.remove(item); s = item[1]
            if unit_live[s.unit] == 0:
                new_session(s.kind, s.unit, now, run=s.run + 1); m["reruns"] += 1
        if now % 60 == 0 and not p.retry_attaches:
            for s in list(sessions):
                if s.kind in ("desk", "a2a") and s.state in ("ready", "waiting", "parked") and s.run == 0 \
                        and now - s.created > A["operator_retry_after"] and rng.random() < A["operator_retry_p_per_min"] \
                        and unit_live[s.unit] < 2:
                    new_session(s.kind, s.unit, now, run=9); m["retry_button_dups"] += 1
        # kflow scheduler tick
        if now % 60 == 0:
            ticks[:] = [t for t in ticks if t[0] > now]
            if p.tick_lease and ticks:
                m["ticks_skipped"] += 1
            else:
                lat = per_min[minute - 1]["succ_lat_sum"] / max(1, per_min[minute - 1]["succ"]) if per_min[minute - 1]["succ"] else 10
                dur = 12 + 2.5 * lat * (1 + per_min[minute - 1]["fail"] / max(1, per_min[minute - 1]["offered"]))
                ticks.append((now + dur, now))
                m["ticks_overlapping"] += len(ticks) > 1
                for unit in list(kflow_pending):
                    if p.tick_lease:
                        del kflow_pending[unit]; new_session("kflow", unit, now)
                    elif unit not in kflow_claimed or len(ticks) > 1:
                        if unit in kflow_claimed:
                            m["kflow_dup_dispatch"] += 1
                        kflow_claimed.add(unit); new_session("kflow", unit, now)
                if not p.tick_lease:
                    for end, started in ticks:
                        if end <= now + 60:
                            kflow_pending.clear()
        # pods and admission
        pods_pending[:] = [x for x in pods_pending if not (x <= now and not (pods := pods + 1) is None)]
        active = [s for s in sessions if s.state in ("ready", "waiting")]
        slots = pods * (12 if p.hpa_inflight else 8)
        limit = min(slots, p.admission) if p.admission else slots
        if p.breaker and breaker.state == "closed":
            while parked:
                s = parked.popleft(); s.state = "queued"; queue.insert(0, s)
        elif p.breaker and parked and breaker.allow():
            s = parked.popleft(); s.state = "queued"; s.permit = True; queue.insert(0, s); m["probes"] += 1
        queue.sort(key=lambda s: (s.prio, s.created))
        while queue and len(active) < limit:
            s = queue.pop(0); s.state = "ready"; s.t_next = now; s.active_since = now; active.append(s)
        # attempts
        offered = [s for s in active if s.state == "ready" and s.t_next <= now]
        rng.shuffle(offered)
        tokens = min(A["burst"], tokens + (A["degr_capacity_per_s"] if degraded else A["capacity_per_s"]))
        gw = min(A["burst"], gw + A["gateway_rate"])
        for s in offered:
            if p.gateway_queue:
                if gw < 1:
                    s.t_next = now + 1; m["deferred"] += 1; continue
                gw -= 1
            if s.permit:
                s.permit = False
            elif p.breaker and not breaker.allow():
                s.state = "parked"; parked.append(s); m["parked"] += 1; continue
            m["offered"] += 1; per_min[minute]["offered"] += 1
            if s.attempt == 0:
                budget.record_first()
            s.attempt += 1
            if tokens >= 1:
                tokens -= 1; m["admitted"] += 1; per_min[minute]["admitted"] += 1
                s.spent += A["gbp_per_admitted"]; m["spend_gbp"] += A["gbp_per_admitted"]
                if degraded and rng.random() < A["degr_err"]:
                    s.outcome = (False, "529"); s.t_next = now + A["err_after"]
                else:
                    lat = rng.lognormvariate(math.log(A["degr_lat_median"] if degraded else A["lat_median"]), A["lat_sigma"])
                    if lat > A["client_timeout"]:
                        s.outcome = (False, "timeout"); s.t_next = now + A["client_timeout"]
                    else:
                        s.outcome = (True, lat); s.t_next = now + lat
            else:
                s.outcome = (False, "429"); s.t_next = now + 0.3
            s.state = "waiting"
        # completions
        for s in active:
            if s.state != "waiting" or s.t_next > now:
                continue
            ok, info = s.outcome
            if p.breaker:
                breaker.record(ok)
            if ok:
                per_min[minute]["succ"] += 1; per_min[minute]["succ_lat_sum"] += info
                s.attempt = 0; s.calls_left -= 1
                if s.calls_left == 0:
                    finish(s, now)
                else:
                    s.state, s.t_next = "ready", now + 1
                continue
            m[f"err_{info}"] += 1; per_min[minute]["fail"] += 1
            if len(p.layers) > 1:
                w = layered_wait(s.attempt, s.kind)
            else:
                w = None if s.attempt >= p.layers[0][0] else backoff(s.attempt, 1.0, 30.0, "full", rng)
                if w is not None and p.budget and not budget.try_spend():
                    w = None; m["budget_refused"] += 1
            if w is not None:
                s.state, s.t_next = "ready", now + w
                m["retries"] += 1
            elif p.park:
                s.state = "parked"; s.attempt = 0; parked.append(s); m["parked"] += 1
                if breaker.state == "closed":
                    s.t_next = now + 30
            else:
                fail(s, now, "retries_exhausted")
        # parked sessions retry later even if the breaker never opened
        if p.park and breaker.state == "closed":
            for s in list(parked):
                if s.t_next <= now:
                    parked.remove(s); s.state = "queued"; queue.insert(0, s)
        # session bound: active time only
        for s in active:
            if s.state in ("ready", "waiting") and now - s.active_since + s.active_time > A["session_bound"]:
                fail(s, now, "session_bound")
        # autoscaler on in-flight sessions
        if p.hpa_inflight and now % 30 == 0 and not (p.drain and p.drain[0] <= now < p.drain[1] + 1200):
            inflight = len([s for s in sessions if s.state in ("ready", "waiting")])
            want = max(3, min(10, math.ceil(inflight / 8)))
            if want > pods + len(pods_pending):
                pods_pending.extend([now + 60] * (want - pods - len(pods_pending)))
        pm = per_min[minute]
        pm["active"] = max(pm["active"], len([s for s in sessions if s.state in ("ready", "waiting")]))
        if now % 60 == 0:
            pm["backlog"] = sum(1 for u, t in unit_arrival.items() if t <= now - 600 and u not in unit_closed)
        pm["pods"] = pods
    # recovery: first minute after the vendor recovered from which backlog stays <= 3 for 10 minutes
    mins = sorted(per_min)
    rec = None
    for i, mm in enumerate(mins):
        if mm * 60 < A["degr_to"]:
            continue
        window = [per_min[x]["backlog"] for x in mins[i:i + 10]]
        fails = sum(per_min[x]["runs_failed"] for x in mins[i:i + 10])
        if len(window) == 10 and max(window) <= 2 and fails == 0:
            rec = mm * 60; break
    dups = {k: sum(max(0, v - 1) for (e, u), v in effects.items() if e == k) for k in ("email", "credit_note", "notify", "keyed_node")}
    dup_notes = [(u, note_amount[u], v - 1) for (e, u), v in effects.items() if e == "credit_note" and v > 1]
    r2 = random.Random(seed + 99)
    approved = [(u, a) for u, a, n in dup_notes for _ in range(n) if r2.random() < A["dup_note_approved_p"]]
    if p.effect_keys:
        m["dups_suppressed"] = sum(dups.values()) + m["a2a_dup_disputes"]
        dups = {k: 0 for k in dups}; approved = []
    m["open_at_end"] = sum(1 for u in unit_arrival if u not in unit_closed)
    waits = sorted((unit_closed[u][1] - t) / 60 if u in unit_closed and unit_closed[u][0] == "done" else 999
                   for u, t in unit_arrival.items() if u.startswith(("desk", "a2a")) and A["degr_from"] - 420 <= t < A["degr_to"])
    m["desk_p90_min"] = waits[int(0.9 * (len(waits) - 1))] if waits else 0
    m["desk_in_window"] = len(waits)
    m["abandoned"] = sum(1 for v in unit_closed.values() if v[0] == "abandoned")
    return dict(m=m, per_min=per_min, recovered=rec, dups=dups, approved=approved, sessions=sessions)


def hhmm(t):
    return "never" if t is None else f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}"


def table(results):
    print(f"{'configuration':<34}{'attempts':>9}{'GBP':>7}{'runs':>8}{'gave':>6}{'desk p90':>10}{'dup':>8}{'dup credit':>12}{'dup':>5}{'dup':>7}")
    print(f"{'':<34}{'sent':>9}{'spent':>7}{'failed':>8}{'up':>6}{'minutes':>10}{'emails':>8}{'notes GBP':>12}{'A2A':>5}{'kflow':>7}")
    for name, r in results:
        m = r["m"]; failed = sum(v for k, v in m.items() if k.startswith("failed_"))
        notes = f"{len(r['approved'])} / {sum(a for _, a in r['approved']):,.0f}"
        a2a = 0 if "dups_suppressed" in m else m["a2a_dup_disputes"]
        kf = 0 if "dups_suppressed" in m else m["kflow_dup_dispatch"]
        p90 = ">60" if m["desk_p90_min"] > 60 else f"{m['desk_p90_min']:.0f}"
        print(f"{name:<34}{m['offered']:>9,.0f}{m['spend_gbp']:>7.0f}{failed:>8,.0f}{m['abandoned']:>6,.0f}{p90:>10}"
              f"{r['dups']['email']:>8}{notes:>12}{a2a:>5.0f}{kf:>7.0f}")


if __name__ == "__main__":
    print("Tue 13 Nov 2029, 09:00-13:00, vendor degraded 09:52-10:30 (synthetic; seed 13; same arrivals for every row)")
    results = [(p.name, simulate(p)) for p in CONFIGS]
    table(results)
    a, f = results[0][1], results[-1][1]
    print(f"desk p90 = arrival to explanation sent, disputes opened {hhmm(ASSUME['degr_from'] - 420)}-{hhmm(ASSUME['degr_to'])} ({int(a['m']['desk_in_window'])} of them)")
    for label, r in (("as deployed", a), ("December", f)):
        pk = max(r["per_min"].items(), key=lambda kv: kv[1]["offered"])
        print(f"{label}: peak {pk[1]['offered']:.0f} attempts in minute {hhmm(pk[0] * 60)}; vendor capacity in the degraded window "
              f"{ASSUME['degr_capacity_per_s'] * 60:.0f}/min; duplicate effects {r['dups']}")
    print("\nas deployed:", {k: int(v) for k, v in sorted(a["m"].items()) if k.startswith(("err_", "failed_", "retry_button", "reruns", "kflow_dup", "ticks_", "abandoned_"))})
    print("December   :", {k: int(v) for k, v in sorted(f["m"].items()) if k.startswith(("err_", "failed_", "parked", "budget", "dups_supp", "ticks_"))})
    if "--timeline" in sys.argv:
        print("\nminute  attempts/min (as deployed | Dec)  active sessions  backlog")
        for mm in range(9 * 60 + 40, 12 * 60 + 10, 5):
            pa, pf = a["per_min"][mm], f["per_min"][mm]
            print(f"{hhmm(mm * 60)}   {pa['offered']:>6.0f} | {pf['offered']:<6.0f}   {pa['active']:>4.0f} | {pf['active']:<4.0f}   {pa['backlog']:>4.0f} | {pf['backlog']:<4.0f}")
