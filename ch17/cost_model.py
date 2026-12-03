"""Listing 17.1: a cost model for long-running and background agents.

Three questions, each answered with arithmetic rather than a model call:
  1. sessions: what does a long task cost as one ever-growing session versus many short sessions with bearings?
  2. attempts: when are parallel attempts (best of k, picked by tests) worth paying for?
  3. review:   what happens to the review queue when one engineer runs n background agents?
Every price and rate below is an ASSUMPTION, printed with the output. Change them and rerun.
Run: python3 cost_model.py   (writes cost_out.json for Figure 17.2)"""
import json

PRICE_IN, PRICE_OUT, CACHE_READ = 2.40, 12.00, 0.10   # £ per million input / output tokens; cached input at 10% of price
FIXED = 9_000            # system prompt + charter + tool definitions re-read on every turn (Kestrel after Ch 6 and Ch 8)
PER_TURN_IN = 2_500      # context each turn adds: tool results as digests (Ch 15), diffs, test summaries
PER_TURN_OUT = 400       # tokens the model writes per turn
BEARINGS = 2_000         # Ch 7 bearings block a fresh session reads: PROGRESS.md, feature list, git log --oneline -20
SETUP_TURNS = 4          # turns a fresh session spends getting its bearings and running the smoke test (Anthropic, 2025)
WINDOW, COMPACT_AT, COMPACT_TO = 200_000, 0.60, 30_000   # Ch 5: compaction at 60% of the window, down to a 30k summary

def session_cost(turns, start_ctx, cached=False, compact=False):
    """Input is re-sent every turn, so a session's input bill grows with the square of its length until compaction."""
    ctx, tin, tout, compactions = start_ctx, 0, 0, 0
    for _ in range(turns):
        if cached:   # the fixed prefix is a cache hit after the first turn; only the growing tail is full price
            tin += FIXED * CACHE_READ + (ctx - FIXED)
        else:
            tin += ctx
        tout += PER_TURN_OUT
        ctx += PER_TURN_IN + PER_TURN_OUT
        if compact and ctx > WINDOW * COMPACT_AT:
            ctx = COMPACT_TO; compactions += 1
            tin += WINDOW * COMPACT_AT; tout += 3_000    # the compaction call reads the whole context and writes a summary
    return tin, tout, compactions

def gbp(tin, tout): return tin / 1e6 * PRICE_IN + tout / 1e6 * PRICE_OUT

def sessions(total_turns=300):
    rows = []
    for label, n_sessions, compact in (("one session, compaction at 60%", 1, True),
                                        ("10 sessions x 30 turns (+4 setup)", 10, False),
                                        ("20 sessions x 15 turns (+4 setup)", 20, False),
                                        ("60 sessions x 5 turns (+4 setup)", 60, False)):
        per = total_turns // n_sessions
        for cached in (False, True):
            tin = tout = comp = 0
            for s in range(n_sessions):
                start = FIXED + (BEARINGS if s or n_sessions > 1 else 0)
                a, b, c = session_cost(per + (SETUP_TURNS if n_sessions > 1 else 0), start, cached=cached, compact=compact)
                tin += a; tout += b; comp += c
            rows.append({"plan": label, "cached": cached, "input_M": round(tin / 1e6, 2), "output_M": round(tout / 1e6, 2),
                         "compactions": comp, "gbp": round(gbp(tin, tout), 2)})
    return rows

def curve(total_turns=300):
    """Cumulative input tokens by turn for the one-session plan (no compaction, as if the window were unlimited),
    the compacted session, and 10 x 30 sessions. Used by Figure 17.2."""
    out = {"turn": [], "one_unbounded": [], "one_compacted": [], "ten_sessions": []}
    c1 = c2 = c3 = 0; x1 = x2 = FIXED; x3 = FIXED + BEARINGS
    for t in range(1, total_turns + 1):
        c1 += x1; x1 += PER_TURN_IN + PER_TURN_OUT
        c2 += x2; x2 += PER_TURN_IN + PER_TURN_OUT
        if x2 > WINDOW * COMPACT_AT: c2 += WINDOW * COMPACT_AT; x2 = COMPACT_TO
        c3 += x3; x3 += PER_TURN_IN + PER_TURN_OUT
        if t % 30 == 0: x3 = FIXED + BEARINGS
        out["turn"].append(t); out["one_unbounded"].append(c1 / 1e6); out["one_compacted"].append(c2 / 1e6)
        out["ten_sessions"].append(c3 / 1e6)
    return out

REVIEW_GBP_PER_MIN = 1.00   # loaded cost of an engineer's review minute, assumed
def attempts():
    """Best of k attempts, the winner picked by tests. Token cost scales with k; human review does not, if and only if
    the tests are trusted to pick. p = chance one attempt passes the hidden checks."""
    rows = []
    for kind, p, c, review_min in (("routine report", 0.85, 1.20, 15), ("hard report", 0.35, 4.00, 40)):
        for k in (1, 2, 3, 5):
            p_any = 1 - (1 - p) ** k
            tokens = k * c
            review = review_min + 3 * (k - 1)            # a quick look at the losing diffs: 3 minutes each
            per_accepted = (tokens + review * REVIEW_GBP_PER_MIN) / p_any
            rows.append({"item": kind, "k": k, "p_any": round(p_any, 3), "tokens_gbp": round(tokens, 2),
                         "review_min": review, "gbp_per_accepted": round(per_accepted, 2)})
    return rows

def review_queue(days=3, hours_agent=20, hours_per_pr=3.0, review_min=35, review_hours=5.0, conflict_min=12):
    """n agents each open a PR every hours_per_pr of background time. One reviewer has review_hours a day.
    Every merge puts the other open PRs that share a file into conflict; a rebase and re-review costs conflict_min."""
    rows = []
    for n in range(1, 6):
        opened = merged = 0; backlog = 0.0; wasted = 0.0
        for d in range(days):
            new = n * hours_agent / hours_per_pr
            opened += new; backlog += new
            minutes = review_hours * 60
            merged_today = 0
            while minutes >= review_min and backlog >= 1:
                minutes -= review_min; backlog -= 1; merged += 1; merged_today += 1
                rebase = min(backlog, n - 1) * conflict_min     # PRs from the other agents that touch the shared registry
                wasted += rebase; minutes -= rebase
        rows.append({"agents": n, "opened": round(opened), "merged": merged, "waiting": round(backlog),
                     "rebase_review_min": round(wasted)})
    return rows

if __name__ == "__main__":
    print(f"ASSUMED: £{PRICE_IN}/M input, £{PRICE_OUT}/M output, cache reads at {int(CACHE_READ*100)}%; "
          f"fixed prefix {FIXED:,}, +{PER_TURN_IN+PER_TURN_OUT:,} tokens/turn, bearings {BEARINGS:,}")
    print("\n1. A 300-turn task, four ways")
    print(f"  {'plan':36} {'cache':>5} {'input M':>8} {'out M':>6} {'compact':>7} {'£':>7}")
    S = sessions()
    for r in S:
        print(f"  {r['plan']:36} {'yes' if r['cached'] else 'no':>5} {r['input_M']:>8} {r['output_M']:>6} {r['compactions']:>7} {r['gbp']:>7.2f}")
    print("\n2. Best of k attempts, winner picked by tests (review valued at £1/min)")
    print(f"  {'item':15} {'k':>2} {'P(any)':>7} {'tokens £':>9} {'review min':>10} {'£/accepted':>11}")
    A = attempts()
    for r in A:
        print(f"  {r['item']:15} {r['k']:>2} {r['p_any']:>7.3f} {r['tokens_gbp']:>9.2f} {r['review_min']:>10} {r['gbp_per_accepted']:>11.2f}")
    print("\n3. One reviewer, n background agents, three days (PR every 3 h of agent time, 35 min review, 5 h/day)")
    print(f"  {'agents':>6} {'opened':>6} {'merged':>6} {'waiting':>7} {'rebase+re-review min':>21}")
    Q = review_queue()
    for r in Q:
        print(f"  {r['agents']:>6} {r['opened']:>6} {r['merged']:>6} {r['waiting']:>7} {r['rebase_review_min']:>21}")
    json.dump({"sessions": S, "attempts": A, "queue": Q, "curve": curve()}, open("cost_out.json", "w"), indent=1)
