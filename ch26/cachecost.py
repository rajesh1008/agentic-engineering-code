"""Listing 26.3: what one 30-turn agent session costs under six cache and routing arrangements (deterministic).

Prefix = tools + system + charter, 13,000 tokens. Each turn appends ~2,500 tokens of tool output and history and
emits 400 tokens. Cache entries are per model and per exact prefix; a read costs 0.1 x input, a write 1.25 x input.
"""
from prices import call_cost

PREFIX, GROWTH, OUT, TURNS = 13_000, 2_500, 400, 30
SMALL_TURNS = set(range(1, TURNS, 2))       # turns a per-step router would send to the small model (searches, reads)

def session(mode):
    cost = 0.0; cached = {"large": 0, "small": 0}; ctx = PREFIX; main_ctx = PREFIX; small_calls = 0
    for t in range(TURNS):
        if mode == "no cache":
            cost += call_cost("large", ctx, OUT)
        elif mode == "stable prefix":
            read = cached["large"]; cost += call_cost("large", 0, OUT, read, ctx - read); cached["large"] = ctx
        elif mode == "timestamp in prefix":          # Chapter 22: 'Current time:' to the second at the top
            cost += call_cost("large", 0, OUT, 0, ctx)
        elif mode == "parked 20 min at turn 15":     # 5-minute entries expire while the session waits
            if t == 15: cached["large"] = 0
            read = cached["large"]; cost += call_cost("large", 0, OUT, read, ctx - read); cached["large"] = ctx
        elif mode == "per-step switching":            # same context, alternate turns on the small model
            m = "small" if t in SMALL_TURNS else "large"; small_calls += m == "small"
            read = cached[m]; cost += call_cost(m, 0, OUT, read, ctx - read); cached[m] = ctx
        elif mode == "delegate to subagent":          # Delegent-style: small model gets a fresh, short context
            if t in SMALL_TURNS:
                small_calls += 1; cost += call_cost("small", 0, 500, 4_000 if t > 1 else 0, 2_000 + (0 if t > 1 else 4_000))
                main_ctx += 500                         # a summary comes back, not the raw output
                continue
            read = cached["large"]; cost += call_cost("large", 0, OUT, read, main_ctx - read); cached["large"] = main_ctx
            main_ctx += GROWTH; continue
        ctx += GROWTH
    return cost, small_calls

if __name__ == "__main__":
    base = session("no cache")[0]
    print(f"30-turn session, prefix {PREFIX:,}, +{GROWTH:,}/turn; large model unless stated")
    for m in ["no cache", "stable prefix", "timestamp in prefix", "parked 20 min at turn 15", "per-step switching", "delegate to subagent"]:
        c, s = session(m)
        print(f"{m:26} GBP {c:6.3f}  {c/base-1:+5.0%} vs no cache  small-model calls {s}")
