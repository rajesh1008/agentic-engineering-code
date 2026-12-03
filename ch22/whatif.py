"""Replay the fortnight with each cause removed, alone and together (synthetic).

Same disputes, same random draws (common random numbers); only the dated changes differ.
"""
import statistics as st
from datetime import datetime

from desk_sim import fixed, run
from traces import Forest, dur_s, pct, start

LO, HI = datetime(2029, 7, 2), datetime(2029, 7, 14)
CASES = [
    ("as it happened", {}),
    ("template fixed (no timestamp)", {"timestamp_from": None}),
    ("page size 200 restored", {"page50_from": None}),
    ("kbg back to nights", {"kbg_day_from": None}),
    ("template + page size", {"timestamp_from": None, "page50_from": None}),
    ("all three", {"timestamp_from": None, "page50_from": None, "kbg_day_from": None}),
]


def summarise(spans):
    f = Forest(spans)
    roots = [r for r in f.roots if LO <= start(r) < HI]
    mins = [dur_s(r) / 60 for r in roots]
    chats = [s for r in roots for s in f.descendants(r) if s["attributes"].get("gen_ai.operation.name") == "chat"]
    retries = sum(s["attributes"]["kestrel.retry.count"] for s in chats) / len(roots)
    gbp = sum((s["attributes"]["gen_ai.usage.input_tokens"] - s["attributes"]["gen_ai.usage.cache_read.input_tokens"]
               - s["attributes"]["gen_ai.usage.cache_write.input_tokens"]) * 2.40
              + s["attributes"]["gen_ai.usage.cache_read.input_tokens"] * 0.24
              + s["attributes"]["gen_ai.usage.cache_write.input_tokens"] * 3.00
              + s["attributes"]["gen_ai.usage.output_tokens"] * 12.00 for s in chats) / 1e6 / len(roots)
    return len(roots), st.median(mins), pct(mins, 0.9), retries, gbp


if __name__ == "__main__":
    print("2-13 July 2029, synthetic desk, same disputes and draws in every row")
    print(f"{'case':<31}{'sessions':>8}{'median':>8}{'p90':>7}{'429s':>7}{'GBP':>7}")
    base = None
    for name, kw in CASES:
        spans, _, _ = run(fixed(**kw))
        n, med, p90, r, gbp = summarise(spans)
        base = base or (med, p90)
        print(f"{name:<31}{n:>8}{med:>8.2f}{p90:>7.2f}{r:>7.1f}{gbp:>7.2f}")
    print("minutes per session (median, p90); 429s = retries per session; GBP = model cost per session")
