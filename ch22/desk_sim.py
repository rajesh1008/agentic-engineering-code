"""A SYNTHETIC dispute desk, instrumented with telemetry.py.

The desk is the Chapter 14 shape (one principal, three readers, a checker) on the kloop
core. Nothing here calls a model: latency, tokens, caching, pagination and the vendor's
rate limit are modelled with the constants in ASSUME, and every random draw is seeded per
dispute, so two configurations see the same disputes (common random numbers).

Three dated changes are switchable, which is what lets whatif.py replay the fortnight:
  timestamp_from  the desk's shared system template gains "Current time: ...", to the second
  page50_from     the ledger API's default page size drops from 200 to 50 lines
  kbg_day_from    the kbg migration backlog starts running in the day on the shared account
"""
import calendar
import hashlib
import math
import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from telemetry import Tracer, VirtualClock, ListExporter, trace_id_for

ASSUME = {
    "model": "vendor-model-2029-04",          # pinned since April (Ch 20); fictional
    "prefill_tok_per_s": 2500,                 # uncached input
    "cached_tok_per_s": 120000,                # cache reads are cheap but not free
    "decode_tok_per_s": 55,                    # output, reasoning included
    "call_overhead_s": 0.4,
    "price_gbp_per_m": {"input": 2.40, "cache_read": 0.24, "cache_write": 3.00, "output": 12.00},
    "cache_ttl_min": 60,                      # the extended TTL Kestrel paid for
    "account_cap_uncached_tpm": 400_000,       # vendor limit on uncached input tokens per minute
    "tokens_per_ledger_row": 28,
    "disputes_per_weekday": 9,
}
PREFIX = {"principal": 11800, "statement-reader": 6200, "ledger-reader": 6400,
          "rules-explainer": 7100, "checker": 5400}


@dataclass(frozen=True)
class Config:
    timestamp_from: datetime = datetime(2029, 6, 28, 15, 10)
    page50_from: datetime = datetime(2029, 7, 2, 10, 0)
    kbg_day_from: datetime = datetime(2029, 7, 2, 9, 30)
    label: str = "as it happened"


def ns(dt: datetime) -> int:
    return calendar.timegm(dt.timetuple()) * 1_000_000_000 + dt.microsecond * 1000


def from_ns(t: int) -> datetime:
    return datetime(1970, 1, 1) + timedelta(microseconds=t // 1000)


def rng_for(*parts) -> random.Random:
    return random.Random(int(hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()[:16], 16))


def weekdays(first: datetime, last: datetime):
    d = first
    while d <= last:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def background_tpm(t: datetime, cfg: Config) -> float:
    """Uncached input tokens per minute from the other meters on the account (kbg, deps loop,
    docs/cleanup loops, support agent). Shape is an assumption; see vendor_usage.csv."""
    h = t.hour + t.minute / 60
    load = 60_000 if 9 <= h < 19 else 10_000                      # support agent
    if 1 <= h < 3:
        load += 200_000                                            # deps loop
    if t.weekday() == 3 and (h >= 22):
        load += 150_000                                            # Thursday cleanup loop
    if h >= 23 or h < 6:
        load += 250_000                                            # kbg, nights
    if cfg.kbg_day_from and t >= cfg.kbg_day_from and 9.5 <= h < 19:
        ramp = min(1.0, (h - 9.5) / 1.5)
        load += 320_000 * ramp * (0.92 + 0.16 * rng_for("kbg", t.date()).random())
    return load


@dataclass
class Dispute:
    id: str
    customer: str
    opened: datetime
    ledger_rows: int
    needs_customer: bool
    customer_wait_h: float
    review_wait_min: float
    review_wait2_min: float


def make_disputes(first=datetime(2029, 6, 18), last=datetime(2029, 7, 20)):
    out, n = [], 4410
    for day in weekdays(first, last):
        r = rng_for("day", day.date())
        k = max(3, int(r.gauss(ASSUME["disputes_per_weekday"], 2.2) + 0.5))
        for _ in range(k):
            n += 1
            rr = rng_for("dispute", n)
            opened = day.replace(hour=9) + timedelta(minutes=rr.uniform(0, 570))
            rows = int(min(2400, max(20, rr.lognormvariate(math.log(260), 1.0))))
            out.append(Dispute(f"D-{n}", f"C{rr.randint(1000, 1180):04d}", opened, rows,
                               rr.random() < 0.45, rr.lognormvariate(math.log(3.0), 0.7),
                               rr.lognormvariate(math.log(12), 0.6), rr.lognormvariate(math.log(12), 0.6)))
    return sorted(out, key=lambda d: d.opened)


class Vendor:
    """Prefix cache + latency + 429s. One instance per simulated day."""
    def __init__(self, cfg: Config, desk_tpm_by_hour: dict):
        self.cfg, self.desk_tpm = cfg, desk_tpm_by_hour
        self.warm = {}                       # prefix hash -> last time used (ns)
        self.calls = []                      # for vendor_usage.csv

    def p429(self, t: datetime) -> float:
        util = (background_tpm(t, self.cfg) + self.desk_tpm.get(t.hour, 0)) / ASSUME["account_cap_uncached_tpm"]
        return max(0.0, min(0.8, (util - 0.92) / 0.12))

    def call(self, clock, rng, agent, prefix_hash, prefix, history, out_tokens, reasoning):
        now = clock.now_ns
        ttl = ASSUME["cache_ttl_min"] * 60 * 1_000_000_000
        warm = self.warm.get(prefix_hash, -ttl - 1) >= now - ttl
        self.warm[prefix_hash] = now
        total_in = prefix + history["sent"] + history["new"]
        # a provider cache matches on an identical prefix: one changed token near the top
        # (a timestamp, say) and nothing after it can be read from the cache
        cache_read = prefix + history["sent"] if warm else 0
        cache_write = total_in - cache_read
        # rate limit: the SDK retries 429s with exponential backoff, inside one client call
        retries, wait_s, events = 0, 0.0, []
        t = from_ns(now)
        while retries < 6 and rng.random() < self.p429(t + timedelta(seconds=wait_s)):
            back = min(2 ** retries, 32) * rng.uniform(0.5, 1.5)
            events.append((wait_s, back))
            wait_s += back
            retries += 1
        uncached = total_in - cache_read
        ttft = (ASSUME["call_overhead_s"] + uncached / ASSUME["prefill_tok_per_s"]
                + cache_read / ASSUME["cached_tok_per_s"])
        decode = (out_tokens + reasoning) / ASSUME["decode_tok_per_s"]
        self.calls.append((t, agent, uncached, cache_read, retries))
        history["sent"] += history["new"]
        history["new"] = 0
        history["hash"] = prefix_hash
        return {"input": total_in, "cache_read": cache_read, "cache_write": cache_write,
                "output": out_tokens + reasoning, "reasoning": reasoning,
                "retries": retries, "retry_wait_s": wait_s, "retry_events": events,
                "ttft_s": ttft, "duration_s": wait_s + ttft + decode}


class Desk:
    def __init__(self, tracer, clock, vendor, cfg):
        self.tr, self.clock, self.vendor, self.cfg = tracer, clock, vendor, cfg
        self.n_call = 0

    def prompt_version(self):
        now = from_ns(self.clock.now_ns)
        return "desk-v42" if self.cfg.timestamp_from and now >= self.cfg.timestamp_from else "desk-v41"

    def prefix_hash(self, agent):
        v = self.prompt_version()
        if v == "desk-v42":   # "Current time: 2029-07-03 14:22:07" rendered on every turn
            stamp = from_ns(self.clock.now_ns).strftime("%Y-%m-%d %H:%M:%S")
            return hashlib.sha256(f"{agent}:{v}:{stamp}".encode()).hexdigest()[:12]
        return hashlib.sha256(f"{agent}:{v}".encode()).hexdigest()[:12]

    def chat(self, d, agent, hist, out_tokens, reasoning, finish="stop"):
        self.n_call += 1
        rng = rng_for("call", d.id, self.n_call)
        ph = self.prefix_hash(agent)
        with self.tr.span(f"chat {ASSUME['model']}", "CLIENT", {
                "gen_ai.operation.name": "chat", "gen_ai.provider.name": "example_vendor",
                "gen_ai.request.model": ASSUME["model"], "gen_ai.conversation.id": d.id,
                "gen_ai.agent.name": agent, "gen_ai.prompt.name": "desk-system",
                "gen_ai.prompt.version": self.prompt_version(), "kestrel.prompt.prefix_hash": ph}) as s:
            u = self.vendor.call(self.clock, rng, agent, ph, PREFIX[agent], hist, out_tokens, reasoning)
            for at, back in u["retry_events"]:
                s.events.append({"name": "kestrel.retry", "time_ns": self.clock.now_ns + int(at * 1e9),
                                 "attributes": {"http.response.status_code": 429, "kestrel.backoff_s": round(back, 2)}})
            self.clock.advance_ms(u["duration_s"] * 1000)
            s.attributes.update({
                "gen_ai.response.model": ASSUME["model"], "gen_ai.response.finish_reasons": [finish],
                "gen_ai.usage.input_tokens": u["input"], "gen_ai.usage.output_tokens": u["output"],
                "gen_ai.usage.cache_read.input_tokens": u["cache_read"],
                "gen_ai.usage.cache_write.input_tokens": u["cache_write"],
                "gen_ai.usage.reasoning.output_tokens": u["reasoning"],
                "gen_ai.response.time_to_first_chunk": round(u["retry_wait_s"] + u["ttft_s"], 3),
                "kestrel.retry.count": u["retries"], "kestrel.retry.wait_s": round(u["retry_wait_s"], 3)})
        return u

    def tool(self, d, name, seconds, result_tokens, hist, extra=None):
        self.n_call += 1
        with self.tr.span(f"execute_tool {name}", "INTERNAL", {
                "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                "gen_ai.tool.type": "function", "gen_ai.tool.call.id": f"call_{d.id}_{self.n_call}",
                **(extra or {})}) as s:
            self.clock.advance_ms(seconds * 1000)
            s.set_attribute("kestrel.tool.result_bytes", result_tokens * 4)
        hist["new"] += result_tokens

    def agent(self, d, name):
        return self.tr.span(f"invoke_agent {name}", "INTERNAL",
                            {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": name,
                             "gen_ai.conversation.id": d.id})

    def session(self, d, start: datetime, n: int):
        self.clock.set(ns(start))
        now = start
        page = 50 if self.cfg.page50_from and now >= self.cfg.page50_from else 200
        H = lambda: {"sent": 0, "new": 600, "hash": None}
        with self.tr.span("invoke_workflow dispute-desk", "INTERNAL", {
                "gen_ai.operation.name": "invoke_workflow", "gen_ai.agent.name": "dispute-desk",
                "gen_ai.conversation.id": d.id, "kestrel.dispute.id": d.id,
                "kestrel.customer.id": d.customer, "kestrel.session": n}, trace_id=trace_id_for(d.id)) as root:
            with self.agent(d, "principal"):
                hp = H()
                self.chat(d, "principal", hp, 180, 600, "tool_calls")
                with self.agent(d, "statement-reader"):
                    h = H(); self.chat(d, "statement-reader", h, 90, 350, "tool_calls")
                    self.tool(d, "statement_fetch", 0.8, 1800, h)
                    self.chat(d, "statement-reader", h, 300, 400)
                with self.agent(d, "ledger-reader"):
                    h = H(); self.chat(d, "ledger-reader", h, 90, 300, "tool_calls")
                    pages = math.ceil(d.ledger_rows / page)
                    for p in range(1, pages + 1):
                        rows = min(page, d.ledger_rows - (p - 1) * page)
                        self.tool(d, "ledger_lines", 0.30 + 0.002 * rows,
                                  rows * ASSUME["tokens_per_ledger_row"], h,
                                  {"kestrel.ledger.page": p, "kestrel.ledger.page_size": page})
                        last = p == pages
                        self.chat(d, "ledger-reader", h, 300 if last else 60, 400 if last else 250,
                                  "stop" if last else "tool_calls")
                    root.add_event("kestrel.fact", {"fact": "ledger_allocations", "source": "ledger-reader"})
                with self.agent(d, "rules-explainer"):
                    h = H(); self.chat(d, "rules-explainer", h, 90, 300, "tool_calls")
                    self.tool(d, "rules_lookup", 0.15, 900, h)
                    self.chat(d, "rules-explainer", h, 260, 450)
                hp["new"] += 2400
                self.chat(d, "principal", hp, 650, 2800, "tool_calls")
                with self.agent(d, "checker"):
                    h = H(); self.tool(d, "recompute_balance", 0.4, 500, h)
                    self.chat(d, "checker", h, 120, 1500)
                    root.add_event("kestrel.checker.verdict", {"verdict": "pass"})
                hp["new"] += 400
                self.chat(d, "principal", hp, 120, 300)
        return from_ns(self.clock.now_ns)


def run(cfg: Config = Config(), first=datetime(2029, 6, 18), last=datetime(2029, 7, 20), seed=22):
    """Returns (spans, dispute_rows, vendor_rows). Two passes per day: the first measures the
    desk's own uncached load by hour, the second applies the account's rate limit to it."""
    spans, rows, vendor_rows = [], [], []
    disputes = make_disputes(first, last)
    by_day = {}
    for d in disputes:
        by_day.setdefault(d.opened.date(), []).append(d)
    for day, ds in sorted(by_day.items()):
        desk_tpm = {}
        for p in (1, 2):
            clock, exp = VirtualClock(), ListExporter()
            vendor = Vendor(cfg, desk_tpm if p == 2 else {})
            desk = Desk(Tracer("kloop-dispute-desk", clock, exp, f"{seed}:{day}"), clock, vendor, cfg)
            day_rows = []
            for d in ds:
                end1 = desk.session(d, d.opened, 1)
                t_sent = end1 + timedelta(minutes=d.review_wait_min)
                if d.needs_customer:
                    start2 = t_sent + timedelta(hours=d.customer_wait_h)
                    end2 = desk.session(d, start2, 2)
                    t_sent = end2 + timedelta(minutes=d.review_wait2_min)
                day_rows.append({"dispute": d.id, "customer": d.customer, "opened": d.opened,
                                 "explained": t_sent, "ledger_rows": d.ledger_rows})
            if p == 1:
                for t, agent, unc, cr, r in vendor.calls:
                    desk_tpm[t.hour] = desk_tpm.get(t.hour, 0) + unc / 60.0
        spans += exp.spans
        rows += day_rows
        vendor_rows += [(t, "dispute-desk", unc, cr, r) for t, agent, unc, cr, r in vendor.calls]
    return spans, rows, vendor_rows


def fixed(**kw) -> Config:
    return replace(Config(), **kw)


if __name__ == "__main__":
    import json, csv, os
    spans, rows, vrows = run()
    os.makedirs("work_traces", exist_ok=True)
    with open("work_traces/spans.jsonl", "w") as f:
        for s in spans:
            f.write(json.dumps(s, sort_keys=True) + "\n")
    with open("work_traces/disputes.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["dispute", "customer", "opened", "explained", "ledger_rows"])
        for r in rows:
            w.writerow([r["dispute"], r["customer"], r["opened"].isoformat(" ", "minutes"),
                        r["explained"].isoformat(" ", "minutes"), r["ledger_rows"]])
    with open("work_traces/vendor_usage.csv", "w", newline="") as f:
        # the vendor's hourly usage export by API key: tokens, no dispute IDs, no agent names
        w = csv.writer(f); w.writerow(["hour", "api_key", "uncached_input_tokens"])
        cfg = Config(); hours = sorted({t.replace(minute=0, second=0, microsecond=0) for t, *_ in vrows})
        desk = {}
        for t, _, unc, cr, r in vrows:
            k = t.replace(minute=0, second=0, microsecond=0); desk[k] = desk.get(k, 0) + unc
        for h in hours:
            w.writerow([h.isoformat(" ", "minutes"), "kestrel-desk", desk.get(h, 0)])
            w.writerow([h.isoformat(" ", "minutes"), "kestrel-other", int(background_tpm(h + timedelta(minutes=30), cfg) * 60)])
    print(f"{len(spans)} spans, {len(rows)} disputes, {len({s['trace_id'] for s in spans})} traces -> work_traces/")
