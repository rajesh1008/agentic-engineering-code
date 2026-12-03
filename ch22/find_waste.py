"""Trace analyser that finds the waste: three literal rules over gen_ai.* spans.

Each finding names the signal, the evidence, when it first appeared (the change to look
for) and the owner the repair goes to, in the same shape as the Ch13 trace miner.
"""
import csv
import statistics as st
from collections import defaultdict
from datetime import datetime, timedelta

from traces import Forest, PERIODS, dur_s, in_period, load, start

OWNERS = {"prefix": "desk prompt template (Divya)", "pages": "ledger tool wrapper (Rahul)",
          "retries": "vendor account and loop schedules (Rahul + Anjali)"}


def daily(spans, pred, value):
    out = defaultdict(list)
    for s in spans:
        if pred(s):
            out[start(s).date()].append(value(s))
    return out


def prefix_churn(spans):
    chats = [s for s in spans if s["attributes"].get("gen_ai.operation.name") == "chat"]
    by_v = defaultdict(list)
    for s in chats:
        by_v[s["attributes"]["gen_ai.prompt.version"]].append(s)
    for v, cs in sorted(by_v.items()):
        per_agent = defaultdict(set)
        for s in cs:
            per_agent[s["attributes"]["gen_ai.agent.name"]].add(s["attributes"]["kestrel.prompt.prefix_hash"])
        distinct = sum(len(h) for h in per_agent.values())
        share = sum(s["attributes"]["gen_ai.usage.cache_read.input_tokens"] for s in cs) / \
            sum(s["attributes"]["gen_ai.usage.input_tokens"] for s in cs)
        if distinct > 0.5 * len(cs):
            yield ("PREFIX_CHURN", OWNERS["prefix"], min(start(s) for s in cs),
                   f"{v}: {distinct} distinct prompt prefixes in {len(cs)} calls across "
                   f"{len(per_agent)} agents; cache share {share:.2f}")
        else:
            yield ("ok", "", None, f"{v}: {distinct} prefixes in {len(cs)} calls; cache share {share:.2f}")


def pagination(spans, f):
    pages = [s for s in spans if "kestrel.ledger.page" in s["attributes"]]
    first_size = {}
    for s in sorted(pages, key=lambda s: s["start_ns"]):
        first_size.setdefault(s["attributes"]["kestrel.ledger.page_size"], start(s))
    sizes = sorted(first_size.items(), key=lambda kv: kv[1])
    if len(sizes) < 2:
        return
    (old, _), (new, when) = sizes[0], sizes[-1]
    count = lambda r: sum(1 for d in f.descendants(r) if "kestrel.ledger.page" in d["attributes"])
    before = [count(r) for r in f.roots if start(r) < when]
    after = [count(r) for r in f.roots if start(r) >= when]
    yield ("PAGINATION_THRASH", OWNERS["pages"], when,
           f"ledger_lines page_size {old} -> {new}; pages per session {st.mean(before):.1f} -> {st.mean(after):.1f} "
           f"(max {max(before)} -> {max(after)}); each page is one more ledger-reader model call over a longer history")


def retries(spans, usage_path="work_traces/vendor_usage.csv"):
    chats = [s for s in spans if s["attributes"].get("gen_ai.operation.name") == "chat"]
    band = lambda t: "09-14" if t.hour < 14 else "14-19"
    share = defaultdict(lambda: [0.0, 0.0])
    for s in chats:
        t = start(s)
        for p in PERIODS:
            if in_period(t, p) and 9 <= t.hour < 19:
                k = (p[0], band(t))
                share[k][0] += s["attributes"]["kestrel.retry.wait_s"]
                share[k][1] += dur_s(s)
    other = defaultdict(list)
    for r in csv.DictReader(open(usage_path)):
        t = datetime.fromisoformat(r["hour"])
        for p in PERIODS:
            if in_period(t, p) and 9 <= t.hour < 19:
                other[(p[0], r["api_key"])].append(int(r["uncached_input_tokens"]) / 60)
    per_day = daily(chats, lambda s: 9 <= start(s).hour < 19, lambda s: s["attributes"]["kestrel.retry.wait_s"])
    base = [sum(per_day[d]) for d in per_day if datetime.combine(d, datetime.min.time()) < PERIODS[0][2]]
    limit = st.mean(base) + 3 * st.pstdev(base)
    first = next(d for d in sorted(per_day) if sum(per_day[d]) > limit)
    lines = [f"retry wait share of model time {k[1]}: {share[k][0] / share[k][1]:.0%} ({k[0][:8]})"
             for k in sorted(share)]
    lines.append("account load 09-19, uncached tokens/min: " + "; ".join(
        f"{k[1]} {k[0][:8]} {st.mean(v) / 1000:.0f}k" for k, v in sorted(other.items())))
    yield ("RATE_LIMIT_CONTENTION", OWNERS["retries"], datetime.combine(first, datetime.min.time()),
           " | ".join(lines))


if __name__ == "__main__":
    spans = load()
    f = Forest(spans)
    findings = list(prefix_churn(spans)) + list(pagination(spans, f)) + list(retries(spans))
    for kind, owner, when, ev in findings:
        if kind == "ok":
            print(f"  ok  {ev}")
            continue
        fmt = "%a %d %b %Y" if (when.hour, when.minute) == (0, 0) else "%a %d %b %Y %H:%M"
        print(f"{kind}  first seen {when:{fmt}}  -> {owner}")
        for part in ev.split(" | "):
            print(f"      {part}")
