"""Chapter 7 mastery lab: a durable session store (AEDM-R06). Deterministic; prints the walkthrough in the book.

    python3 sessionlab.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import memmath as mm
import fixtures as fx
from eventlog import EventLog, task_init, task_reducer
from facts import FactStore
from gate import admit
from handoff import render, check
import retrieve as rv

SNAP_EVERY = 8


def hr(title):
    print(f"\n== {title}")


def build_run(log, upto=None):
    """Append the KES-640 events, snapshotting every SNAP_EVERY events. Returns tag -> seq."""
    tags, state = {}, task_init()
    for i, (kind, payload) in enumerate(fx.EVENTS[:upto], start=1):
        seq = log.append(fx.RUN, kind, payload)
        state = task_reducer(state, kind, payload)
        if "tag" in payload:
            tags[payload["tag"]] = seq
        if seq % SNAP_EVERY == 0:
            log.snapshot(fx.RUN, seq, state)
    return tags


def section1_log():
    hr("1. The event log survives the crash; snapshots bound the replay")
    log = EventLog()
    build_run(log, upto=fx.CRASH_AFTER)
    state, n = log.replay(fx.RUN, task_reducer, task_init)
    full, n_full = log.replay(fx.RUN, task_reducer, task_init, use_snapshot=False)
    print(f"durable events at the crash: {fx.CRASH_AFTER}; latest snapshot at seq {log.latest_snapshot(fx.RUN)[0]}")
    print(f"resume replays {n} events from the snapshot (a full replay would read {n_full}); states equal: {state == full}")
    passing = sorted(k for k, v in state["features"].items() if v["status"] == "passing")
    prog = sorted(k for k, v in state["features"].items() if v["status"] == "in_progress")
    print(f"bearings from the log: passing {passing}; in progress {prog}; decisions {sorted(state['decisions'])}")
    print(f"chain intact: {log.verify(fx.RUN) is None}")
    # tamper: someone 'tidies' decision D3 in the database
    log.db.execute("UPDATE events SET payload=replace(payload,'7821','7820') WHERE run=? AND kind='decision'", (fx.RUN,))
    print(f"after editing decision D3 in place, verify() reports the first bad event at seq {log.verify(fx.RUN)}")
    return log


def section2_handoff():
    hr("2. The handoff is rendered from the log, then checked")
    log = EventLog()
    build_run(log)
    state, _ = log.replay(fx.RUN, task_reducer, task_init)
    text = render(fx.RUN, "Post ICICI charges on split payments to 7821 from 1 Feb 2027 per the KES-640 contract.", state)
    print(text.rstrip())
    fails, warns = check(text, set(state["commits"].values()))
    print(f"check: {'PASS' if not fails else 'FAIL'} ({len(fails)} failures, {len(warns)} warnings)")
    forged = text.replace("e07f8a1", "e07f8a2")
    f2, _ = check(forged, set(state["commits"].values()))
    print(f"a hand-edited handoff citing e07f8a2 instead: {f2}")
    return log


def section3_gate(log):
    hr("3. The write gate decides what may become memory")
    tags = {p["tag"]: s for s, k, p in log.events(fx.RUN) if "tag" in p}
    counts = {}
    for label, w in fx.WRITES:
        w = dict(w)
        w["prov"] = tags.get(w["prov"], int(w["prov"]) if w["prov"].isdigit() else None) if w["prov"] else None
        decision, reasons = admit(w, log, fx.RUN)
        counts[decision] = counts.get(decision, 0) + 1
        print(f"{label:58s} {decision:10s} {','.join(reasons)}")
    print("totals: " + ", ".join(f"{k} {counts[k]}" for k in ("ACCEPT", "NOTE", "QUARANTINE", "REJECT") if k in counts))


def load_store():
    st = FactStore()
    for subj, val, vf, rec, src, who, ticket in fx.FACTS:
        st.assert_fact(fx.TENANT, subj, val, vf, rec, src, who, ticket)
    return st


def section4_bitemporal(st):
    hr("4. Bitemporal facts: what was true, and what we believed")
    print(f"rows recorded: {st.count(fx.TENANT)} for {len(fx.FACTS)} assertions over {len(st.subjects(fx.TENANT))} subjects")
    for v, vf, vt, rec, ret in st.history(fx.TENANT, "policy.split_tolerance"):
        print(f"  split_tolerance  {v:48s} valid {vf}..{vt}  recorded {rec}  retracted {ret or '-'}")
    s = "policy.split_tolerance"
    print(f"true on 2027-01-20, as believed on 2027-01-21: {st.as_of(fx.TENANT, s, '2027-01-20', '2027-01-21')['value']}")
    print(f"true on 2027-01-20, as believed today:         {st.as_of(fx.TENANT, s, '2027-01-20')['value']}")
    a = "account.bank_charges.icici"
    print(f"ICICI charges, statement of 2027-01-31: {st.as_of(fx.TENANT, a, '2027-01-31')['value']}; "
          f"of 2027-02-01: {st.as_of(fx.TENANT, a, '2027-02-01')['value']}; of 2026-11-20: {st.as_of(fx.TENANT, a, '2026-11-20')}")


def assertion_log():
    """The naive memory: one note per assertion, in the order written, never edited."""
    return [dict(subject=s, value=v, valid_from=vf, recorded_at=rec) for s, v, vf, rec, *_ in fx.FACTS]


def section5_retrieval(st):
    hr("5. Four readers, twenty questions (6 stable, 4 changed, 5 as-of, 5 never recorded); c_wrong 5, c_abstain 1")
    corpus = assertion_log()
    qs = [dict(id=i, kind=k, text=t, answer=a, **({"as_of": d} if d else {})) for i, k, t, a, d in fx.QUESTIONS]
    calib, test = qs[0::2], qs[1::2]
    # choose tau on the calibration half only: the smallest cost over a grid of subject-match scores
    grid = [x / 4 for x in range(0, 33)]
    def cost(res):
        return mm.expected_cost(res["correct"], res["wrong"], res["abstained"], 5, 1)
    best = min(grid, key=lambda t: (cost(rv.evaluate("bitemporal+abstain", st, fx.TENANT, fx.DESC, calib, fx.TODAY, tau=t)), t))
    print(f"tau chosen on the 10 calibration questions: {best:.2f}")
    print(f"{'reader':22s}{'correct':>8s}{'wrong':>7s}{'abstain':>8s}{'cost':>6s}{'tokens':>8s}   by kind (correct/total)")
    results = {}
    for name in ("similarity", "similarity+recency", "bitemporal", "bitemporal+abstain"):
        res = rv.evaluate(name, st, fx.TENANT, fx.DESC, qs, fx.TODAY, corpus=corpus, tau=best, half_life=30)
        results[name] = res
        kinds = {}
        for qid, kind, verdict, _ in res["rows"]:
            c, n = kinds.get(kind, (0, 0))
            kinds[kind] = (c + (verdict == "correct"), n + 1)
        bk = " ".join(f"{k} {c}/{n}" for k, (c, n) in kinds.items())
        print(f"{name:22s}{res['correct']:8d}{res['wrong']:7d}{res['abstained']:8d}{cost(res):6d}{res['tokens']:8d}   {bk}")
    t_res = rv.evaluate("bitemporal+abstain", st, fx.TENANT, fx.DESC, test, fx.TODAY, tau=best)
    lo, hi = mm.wilson(t_res["correct"], len(test))
    print(f"held-out half only (bitemporal+abstain): {t_res['correct']}/{len(test)} correct, "
          f"Wilson 95% interval {lo:.2f} to {hi:.2f}")
    for name in ("similarity", "similarity+recency", "bitemporal+abstain"):
        wrong = [q for q, k, v, a in results[name]["rows"] if v == "wrong"]
        print(f"{name} wrong on: {' '.join(wrong)}")
    return results


def section6_erasure():
    hr("6. Erasure without breaking the chain")
    log = EventLog()
    build_run(log)
    log.put_pii("pii:c-0142", "customer:brightwell", "Brightwell Foods Ltd, accounts@brightwell.example")
    before = log.get_pii("pii:c-0142")
    n = log.erase_tenant_pii("customer:brightwell")
    print(f"personal data held by reference: {before is not None}; rows erased: {n}; "
          f"lookup after erasure: {log.get_pii('pii:c-0142')}; chain still intact: {log.verify(fx.RUN) is None}")
    st = load_store()
    st.assert_fact("acme-trial", "owner.matching", "J. Doe", "2027-01-01", "2027-01-02", "charter", "trial", "t")
    print(f"tenant erase: acme-trial rows {st.erase_tenant('acme-trial')} deleted; kestrel rows untouched: {st.count(fx.TENANT)}")


def section7_effects():
    hr("7. Effects: reserve, call, commit; resume holds the in-flight item")
    log = EventLog()
    ledger = {}                              # the external system: idempotency key -> adjustment
    run = "R-0129"
    def post(key, amount, use_key=True):
        k = key if use_key else f"{key}#{len(ledger)}"
        ledger.setdefault(k, amount)
    items = [(f"{run}:adj:{i:03d}", 100 + i) for i in range(1, 41)]
    crash_at = 23                            # the ledger accepts item 23, the process dies before commit
    for key, amt in items[:crash_at]:
        log.reserve(key, run)
        post(key, amt)
        if key.endswith(f"{crash_at:03d}"):
            break
        log.commit_effect(key, {"posted": amt}, run, {"key": key})
    held = log.in_flight(run)
    for key, amt in items:
        if log.reserve(key, run):
            post(key, amt)
            log.commit_effect(key, {"posted": amt}, run, {"key": key})
    print(f"items 40, crash after the ledger accepted item {crash_at}; held for a person on resume: {held}")
    print(f"ledger entries {len(ledger)} for {len(items)} items; duplicates {len(ledger) - len(items)}; "
          f"{len(held)} item waits for a person to confirm it posted")
    naive = {}
    for key, amt in items[:crash_at]:
        naive[f"{key}#{len(naive)}"] = amt
    for key, amt in items[crash_at - 1:]:     # resume from the last checkpoint (item 22), without keys
        naive[f"{key}#{len(naive)}"] = amt
    print(f"the same crash without keys, resuming from the last checkpoint: {len(naive)} ledger entries, "
          f"{len(naive) - 40} duplicate")


def section8_math():
    hr("8. The arithmetic in the text")
    for r in (0.95, 0.9, 0.8):
        print(f"handoff keeps each decision w.p. {r}: P(both of 2 survive 1 handoff) {mm.survival_all(r, 2, 1):.3f}; "
              f"expected lost of 10 after 3 handoffs {mm.expected_lost(r, 10, 3):.2f}")
    s, c, h = 40, 1, 0.002
    print(f"snapshot: s={s}, c={c}, h={h}: k* = {mm.snapshot_interval_opt(s, c, h):.0f}")
    for k in (25, 100, 200, 400, 1000):
        print(f"  k={k:5d} analytic {mm.snapshot_cost_per_event(k, s, c, h):.4f}  simulated {mm.simulate_snapshot_cost(k, s, c, h):.4f}")
    for n, b in ((10**6, 64), (10**9, 64), (10**9, 122)):
        print(f"collision, {n:.0e} keys of {b} random bits: {mm.p_key_collision(n, b):.3e}")
    lam = 1 / 90
    for T in (7, 30, 90):
        print(f"stale: lam=1/90 per day, revalidate every {T:3d} days: analytic {mm.mean_stale_fraction(lam, T):.4f}, "
              f"first-order {lam * T / 2:.4f}, simulated {mm.simulate_stale_fraction(lam, T):.4f}")
    cv, ce, q = 5.0, 30.0, 0.5
    print(f"revalidation interval: cv={cv}, ce={ce}, q={q}/day: T* first-order {mm.revalidation_interval_opt(cv, ce, q, lam):.2f} days, "
          f"exact {mm.revalidation_interval_exact(cv, ce, q, lam):.2f} days")
    print(f"decay, half-life 30 days: superseded fact (70 days) beats its correction (7 days) when the similarity gap "
          f"exceeds {mm.min_similarity_gap_to_overtake(70, 7, 30):.3f}")
    for f, k in ((0.001, 5), (0.001, 50), (0.01, 5)):
        print(f"poison fraction {f}, k={k}: P(>=1 poisoned in context) {mm.p_poison_in_context(f, k):.4f}")
    print(f"gate passes poison w.p. 0.1: stored fraction from f=0.01 becomes {mm.stored_poison_fraction(0.01, 0.1):.5f}")
    print(f"answer threshold, c_wrong=5, c_abstain=1: answer only if P(correct) > {mm.answer_threshold(5, 1):.2f}")


def main():
    section1_log()
    log = section2_handoff()
    section3_gate(log)
    st = load_store()
    section4_bitemporal(st)
    section5_retrieval(st)
    section6_erasure()
    section7_effects()
    section8_math()


if __name__ == "__main__":
    main()
