"""Listing 17.11: an exploratory long session, four ways (KES-1226, deleting `kreports`).

Exploratory work has no item list at the start: each lead (a caller of the old library) is found while working,
and some leads turn out to need several attempts. The question is how to run one long session safely.
  keep-going : one session until done or the run ceiling; compaction at 60% keeps a summary of every failure
  reset-on-3 : the session ends after 3 failed attempts in a row (or 60 turns); a handoff note starts the next one
  reset-each : the session ends after every failed attempt
  per-lead   : the session ends after every attempt, pass or fail (one lead per session)
Failure history raises the error rate of later attempts (after Yang, 2026, and Wang et al., 2026; the factor here
is an ASSUMPTION, milder than either paper's fit). Handoffs are not free: each costs setup turns, and a note can
drop a lesson, which costs the next session extra attempts. Every number is printed. Run: python3 explore.py"""
import random, statistics
from cost_model import FIXED, BEARINGS, PRICE_IN, PRICE_OUT, PER_TURN_OUT

LEADS = 24                 # callers of kreports found in the end (not known at the start)
HARD = {5, 11, 17, 18}     # leads that need a real idea: base pass rate 0.30 instead of 0.80
BASE_P, HARD_P = 0.80, 0.30
CONTAM = 0.35              # each failure kept in context divides the pass rate by (1 + 0.35 x failures)
TURNS_PER_ATTEMPT = 6
TURN_GROWTH = 2_200        # tokens of context each turn adds (diffs and test digests)
SETUP_TURNS = 4            # bearings and smoke test at the start of every session
NOTE_LOSS = 0.15           # chance a handoff note drops a lesson about the current lead (+2 attempts later)
SESSION_TURNS = 60         # Ch 15 headless bound, per session
RUN_GBP = 40.0             # ceiling for the whole exploratory task
WINDOW, COMPACT_AT, COMPACT_TO = 200_000, 0.60, 30_000

def turn_cost(ctx):
    return (ctx * PRICE_IN + PER_TURN_OUT * PRICE_OUT) / 1e6

def run(policy, rng):
    """Bounded sessions: each starts clean, does setup, and ends on its reset rule or the 60-turn bound."""
    done, spent, sessions, turns_total, lost = 0, 0.0, 0, 0, 0
    owed = {}                                    # lead -> attempts owed because a note dropped a lesson
    while done < LEADS and spent < RUN_GBP:
        sessions += 1; ctx = FIXED + BEARINGS; fails_ctx = 0; streak = 0; turns = 0
        for _ in range(SETUP_TURNS):
            spent += turn_cost(ctx); ctx += TURN_GROWTH; turns += 1
        while done < LEADS and spent < RUN_GBP and turns < SESSION_TURNS:
            p = (HARD_P if done in HARD else BASE_P) / (1 + CONTAM * fails_ctx)
            for _ in range(TURNS_PER_ATTEMPT):
                spent += turn_cost(ctx); ctx += TURN_GROWTH; turns += 1
            if owed.get(done, 0) > 0:
                owed[done] -= 1; ok = False      # re-learning what the last note forgot
            else:
                ok = rng.random() < p
            if ok:
                done += 1; streak = 0
                if policy == "per-lead":
                    break
            else:
                fails_ctx += 1; streak += 1
                if policy in ("reset-each", "per-lead") or (policy == "reset-on-3" and streak >= 3):
                    break
        if done < LEADS and streak and rng.random() < NOTE_LOSS:   # only a session that ends mid-lead has a lesson to lose
            owed[done] = owed.get(done, 0) + 2; lost += 1
        turns_total += turns
    return done, spent, sessions, turns_total, lost

def keep_going(rng):
    """One session with no per-session bound: compaction is the only reset."""
    done, spent, turns = 0, 0.0, 0; ctx = FIXED + BEARINGS; fails_ctx = 0
    while done < LEADS and spent < RUN_GBP:
        p = (HARD_P if done in HARD else BASE_P) / (1 + CONTAM * fails_ctx)
        for _ in range(TURNS_PER_ATTEMPT):
            spent += turn_cost(ctx); ctx += TURN_GROWTH; turns += 1
            if ctx > WINDOW * COMPACT_AT:
                ctx = COMPACT_TO; fails_ctx //= 2
        if rng.random() < p: done += 1
        else: fails_ctx += 1
    return done, spent, 1, turns, 0

if __name__ == "__main__":
    TRIALS = 500
    print(f"ASSUMED: {LEADS} leads ({len(HARD)} hard: pass {HARD_P} vs {BASE_P}); failures in context divide the pass rate "
          f"by 1+{CONTAM}n; {TURNS_PER_ATTEMPT} turns/attempt; handoff note drops a lesson {NOTE_LOSS:.0%} of the time "
          f"(+2 attempts); run ceiling £{RUN_GBP:.0f}; {TRIALS} seeded trials per policy\n")
    print(f"  {'policy':<12} {'all 24 found':>12} {'leads mean':>10} {'£ mean':>7} {'£ p90':>6} {'sessions':>8} {'turns':>6} {'notes lost':>10}")
    for policy in ("keep-going", "reset-on-3", "reset-each", "per-lead"):
        rng = random.Random(1226); rows = []
        for _ in range(TRIALS):
            rows.append(keep_going(rng) if policy == "keep-going" else run(policy, rng))
        full = sum(1 for r in rows if r[0] == LEADS) / TRIALS
        cost = sorted(r[1] for r in rows)
        print(f"  {policy:<12} {full:>12.1%} {statistics.mean(r[0] for r in rows):>10.1f} {statistics.mean(cost):>7.2f} "
              f"{cost[int(0.9 * TRIALS)]:>6.2f} {statistics.mean(r[2] for r in rows):>8.1f} {statistics.mean(r[3] for r in rows):>6.0f} "
              f"{statistics.mean(r[4] for r in rows):>10.1f}")
    print("\nSame policies with no contamination (CONTAM = 0): does the reset still pay?")
    CONTAM = 0.0
    for policy in ("keep-going", "reset-on-3", "reset-each", "per-lead"):
        rng = random.Random(1226)
        rows = [keep_going(rng) if policy == "keep-going" else run(policy, rng) for _ in range(TRIALS)]
        full = sum(1 for r in rows if r[0] == LEADS) / TRIALS
        print(f"  {policy:<12} {full:>12.1%} {statistics.mean(r[0] for r in rows):>10.1f} {statistics.mean(r[1] for r in rows):>7.2f}")
    CONTAM = 0.35
    print("\nHandoff quality: the chance a note drops a lesson (contamination back at 0.35)")
    print(f"  {'note loss':<10} {'reset-on-3 all 24':>17} {'£':>6} {'reset-each all 24':>17} {'£':>6} {'per-lead all 24':>15} {'£':>6}")
    for loss in (0.0, 0.15, 0.30, 0.50):
        NOTE_LOSS = loss; out = []
        for policy in ("reset-on-3", "reset-each", "per-lead"):
            rng = random.Random(1226); rows = [run(policy, rng) for _ in range(TRIALS)]
            out += [sum(1 for r in rows if r[0] == LEADS) / TRIALS, statistics.mean(r[1] for r in rows)]
        print(f"  {loss:<10.0%} {out[0]:>17.1%} {out[1]:>6.2f} {out[2]:>17.1%} {out[3]:>6.2f} {out[4]:>15.1%} {out[5]:>6.2f}")
