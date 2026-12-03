"""Where did the time go, and why? Run over the synthetic fortnight's spans.

Part 1 reads the spans as Kestrel's Ch14 traces held them (names, IDs, times, agent names,
fact events). Part 2 reads the same spans with the gen_ai.* and kestrel.* attributes the
desk began emitting on 16 July 2029.
"""
import statistics as st
from collections import defaultdict
from datetime import timedelta

from traces import Forest, PERIODS, disputes, dur_s, in_period, load, pct, start

AGENTS = ["principal", "statement-reader", "ledger-reader", "rules-explainer", "checker"]


def where():
    f = Forest(load(level="ch14"))
    print("WHERE: the Ch14 trace (names, IDs, times, agent names; no usage, cache or retries)")
    print(f"  {'period':<22}{'sessions':>9}{'median min':>12}{'p90 min':>9}")
    per_agent = {}
    for p in PERIODS:
        roots = [r for r in f.roots if in_period(start(r), p)]
        mins = [dur_s(r) / 60 for r in roots]
        print(f"  {p[0]:<22}{len(roots):>9}{st.median(mins):>12.2f}{pct(mins, 0.9):>9.2f}")
        tot = defaultdict(float)
        for r in roots:
            for s in f.descendants(r):
                tot[f.agent_of[s['span_id']]] += f.exclusive_s(s)
        per_agent[p[0]] = {a: tot[a] / len(roots) for a in AGENTS}
    b, i = (per_agent[p[0]] for p in PERIODS)
    print("  mean seconds per session, by agent (exclusive time)")
    print(f"  {'agent':<18}{'baseline':>9}{'incident':>9}{'change':>8}")
    for a in AGENTS:
        print(f"  {a:<18}{b[a]:>9.1f}{i[a]:>9.1f}{i[a] - b[a]:>+8.1f}")
    rows = disputes()
    print("  dashboard: weekly median time from opened to explanation sent (includes reviews and customer waits)")
    for wk in range(5):
        lo = PERIODS[0][1] + timedelta(days=7 * wk)
        hrs = [(r["explained"] - r["opened"]).total_seconds() / 3600 for r in rows if lo <= r["opened"] < lo + timedelta(days=7)]
        h = st.median(hrs)
        print(f"    week of {lo:%d %b}   {int(h)} h {round((h % 1) * 60):02d} min   (n={len(hrs)})")
    have = {k for s in load(level="ch14") for k in s["attributes"]}
    print("  attributes present:", ", ".join(sorted(have)))


def why():
    spans = load(level="full")
    f = Forest(spans)
    print("\nWHY: the same spans with gen_ai.* and kestrel.* attributes")
    chats = [s for s in spans if s["attributes"].get("gen_ai.operation.name") == "chat"]
    print("  cache reads as a share of input tokens, by prompt version")
    for v in ("desk-v41", "desk-v42"):
        cs = [s for s in chats if s["attributes"]["gen_ai.prompt.version"] == v]
        inp = sum(s["attributes"]["gen_ai.usage.input_tokens"] for s in cs)
        cr = sum(s["attributes"]["gen_ai.usage.cache_read.input_tokens"] for s in cs)
        hashes = len({s["attributes"]["kestrel.prompt.prefix_hash"] for s in cs})
        first = min(start(s) for s in cs)
        print(f"    {v}: {len(cs):>5} calls, cache share {cr / inp:.2f}, distinct prefixes {hashes:>5}, first call {first:%a %d %b %H:%M}")
    print(f"  {'per session (mean)':<34}{'baseline':>9}{'incident':>9}")
    stats = {}
    for p in PERIODS:
        roots = [r for r in f.roots if in_period(start(r), p)]
        n = len(roots)
        acc = defaultdict(float)
        for r in roots:
            for s in f.descendants(r):
                a = s["attributes"]
                if a.get("gen_ai.operation.name") == "chat":
                    unc = a["gen_ai.usage.input_tokens"] - a["gen_ai.usage.cache_read.input_tokens"]
                    acc["model calls"] += 1
                    acc["input tokens (k)"] += a["gen_ai.usage.input_tokens"] / 1000
                    acc["uncached input tokens (k)"] += unc / 1000
                    acc["429 retries"] += a["kestrel.retry.count"]
                    acc["s waiting on retries"] += a["kestrel.retry.wait_s"]
                    acc["s prefilling uncached input"] += unc / 2500
                    acc["s decoding output"] += a["gen_ai.usage.output_tokens"] / 55
                    acc["s other model time"] += dur_s(s) - a["kestrel.retry.wait_s"] - unc / 2500 - a["gen_ai.usage.output_tokens"] / 55
                    acc["cost GBP"] += ((a["gen_ai.usage.input_tokens"] - a["gen_ai.usage.cache_read.input_tokens"] - a["gen_ai.usage.cache_write.input_tokens"]) * 2.40
                                        + a["gen_ai.usage.cache_read.input_tokens"] * 0.24
                                        + a["gen_ai.usage.cache_write.input_tokens"] * 3.00
                                        + a["gen_ai.usage.output_tokens"] * 12.00) / 1e6
                elif a.get("gen_ai.operation.name") == "execute_tool":
                    acc["tool calls"] += 1
                    acc["s in tools"] += dur_s(s)
                    if a.get("gen_ai.tool.name") == "ledger_lines":
                        acc["ledger_lines pages"] += 1
        stats[p[0]] = {k: v / n for k, v in acc.items()}
    b, i = (stats[p[0]] for p in PERIODS)
    order = ["model calls", "tool calls", "ledger_lines pages", "input tokens (k)", "uncached input tokens (k)",
             "429 retries", "s waiting on retries", "s prefilling uncached input", "s decoding output",
             "s other model time", "s in tools", "cost GBP"]
    for k in order:
        print(f"  {k:<34}{b.get(k, 0):>9.2f}{i.get(k, 0):>9.2f}")
    secs = [k for k in order if k.startswith("s ")]
    delta = sum(i[k] - b[k] for k in secs)
    print(f"  added seconds per session: {delta:.0f}, of which")
    for k in secs:
        print(f"    {k[2:]:<30}{i[k] - b[k]:>+7.0f} s  ({(i[k] - b[k]) / delta:>4.0%})")
    sizes = defaultdict(int)
    for s in spans:
        if s["attributes"].get("gen_ai.tool.name") == "ledger_lines":
            sizes[(start(s) >= PERIODS[1][1], s["attributes"]["kestrel.ledger.page_size"])] += 1
    print("  ledger_lines page_size seen:", ", ".join(f"{'Jul' if k[0] else 'Jun'} {k[1]}: {v}" for k, v in sorted(sizes.items())))


if __name__ == "__main__":
    where()
    why()
