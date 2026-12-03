"""Alert rules replayed over the synthetic spans (18 Jun-20 Jul) and the May exceptions queue.

The question is the one a post-mortem asks of every monitor: had this rule existed, when
would it first have fired, and who would it have reached?
"""
import csv
import statistics as st
from collections import deque
from datetime import datetime, timedelta

from traces import Forest, dur_s, load, start

BUSINESS = (9, 19)   # IST, Pune + Leeds morning overlap


def in_hours(t):
    return t.weekday() < 5 and BUSINESS[0] <= t.hour < BUSINESS[1]


def business_age(raised, now):
    t, age = raised, timedelta()
    step = timedelta(minutes=1)
    while t < now:
        if in_hours(t):
            age += step
        t += step
    return age


def first(events):
    return next(iter(events), None)


def cache_rule(chats, window=timedelta(minutes=30), floor=0.5, min_calls=20):
    q = deque()
    for s in chats:
        t = start(s)
        q.append(s)
        while start(q[0]) < t - window:
            q.popleft()
        if len(q) >= min_calls:
            inp = sum(x["attributes"]["gen_ai.usage.input_tokens"] for x in q)
            cr = sum(x["attributes"]["gen_ai.usage.cache_read.input_tokens"] for x in q)
            if cr / inp < floor:
                yield t, f"cache share {cr / inp:.2f} over {len(q)} calls in 30 min"


def slo_rule(roots, target_min=6.0, short=6, short_bad=3, long=20, long_bad=5):
    recent = deque(maxlen=long)
    for r in roots:
        if not in_hours(start(r)):
            continue
        recent.append(dur_s(r) / 60 > target_min)
        last = list(recent)[-short:]
        if len(recent) == long and sum(last) >= short_bad and sum(recent) >= long_bad:
            yield start(r), f"{sum(last)} of last {short} and {sum(recent)} of last {long} sessions over {target_min:.0f} min"


def retry_rule(chats, window=timedelta(hours=1), ceiling=0.10, min_calls=10):
    q = deque()
    for s in chats:
        t = start(s)
        q.append(s)
        while start(q[0]) < t - window:
            q.popleft()
        if len(q) >= min_calls and in_hours(t):
            wait = sum(x["attributes"]["kestrel.retry.wait_s"] for x in q)
            tot = sum(dur_s(x) for x in q)
            if wait / tot > ceiling:
                yield t, f"retry wait {wait / tot:.0%} of model time over the last hour ({len(q)} calls)"


def cost_rule(roots, f, baseline_gbp, factor=2.0, n=20):
    recent = deque(maxlen=n)
    for r in roots:
        g = 0.0
        for s in f.descendants(r):
            a = s["attributes"]
            if a.get("gen_ai.operation.name") == "chat":
                g += ((a["gen_ai.usage.input_tokens"] - a["gen_ai.usage.cache_read.input_tokens"]
                       - a["gen_ai.usage.cache_write.input_tokens"]) * 2.40
                      + a["gen_ai.usage.cache_read.input_tokens"] * 0.24
                      + a["gen_ai.usage.cache_write.input_tokens"] * 3.00
                      + a["gen_ai.usage.output_tokens"] * 12.00) / 1e6
        recent.append(g)
        if len(recent) == n and st.mean(recent) > factor * baseline_gbp:
            yield start(r), f"mean GBP {st.mean(recent):.2f} per session over last {n} (baseline {baseline_gbp:.2f})"


def queue_rule(path="fixture_exceptions_may2029.csv", kinds=("payment_against_settled_invoice",),
               limit=timedelta(hours=1)):
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        r["raised"] = datetime.fromisoformat(r["raised"]); r["acknowledged"] = datetime.fromisoformat(r["acknowledged"])
    paging = [r for r in rows if r["kind"] in kinds]
    t = min(r["raised"] for r in paging)
    while t < datetime(2029, 5, 19):
        open_ = [r for r in paging if r["raised"] <= t < r["acknowledged"]]
        if open_ and business_age(min(r["raised"] for r in open_), t) >= limit:
            return t, (f"{len(open_)} unacknowledged {kinds[0]} flags, oldest raised "
                       f"{min(r['raised'] for r in open_):%a %H:%M}; {len(rows) - len(paging)} routine flags that week went to the digest")
        t += timedelta(minutes=1)


if __name__ == "__main__":
    spans = load()
    f = Forest(spans)
    chats = sorted((s for s in spans if s["attributes"].get("gen_ai.operation.name") == "chat"), key=lambda s: s["start_ns"])
    roots = sorted(f.roots, key=lambda s: s["start_ns"])
    base_roots = [r for r in roots if start(r) < datetime(2029, 6, 23)]
    base_gbp = st.mean(sum(((a := s["attributes"])["gen_ai.usage.input_tokens"] - a["gen_ai.usage.cache_read.input_tokens"]
                            - a["gen_ai.usage.cache_write.input_tokens"]) * 2.40 + a["gen_ai.usage.cache_read.input_tokens"] * 0.24
                           + a["gen_ai.usage.cache_write.input_tokens"] * 3.00 + a["gen_ai.usage.output_tokens"] * 12.00
                           for s in f.descendants(r) if s["attributes"].get("gen_ai.operation.name") == "chat") / 1e6
                       for r in base_roots)
    rules = [("cache share < 0.5 (ticket: prompt owner)", first(cache_rule(chats))),
             ("desk SLO burn: 90% of sessions <= 6 min (page: desk on-call)", first(slo_rule(roots))),
             ("retry wait > 10% of model time (ticket: account owner)", first(retry_rule(chats))),
             ("cost per session > 2x baseline (ticket: Rahul)", first(cost_rule(roots, f, base_gbp))),
             ("money-moving exception unacknowledged > 1 business hour (page: payments on-call)", queue_rule())]
    for name, hit in rules:
        print(name)
        print(f"    first fires {hit[0]:%a %d %b %Y %H:%M}: {hit[1]}" if hit else "    never fires")
