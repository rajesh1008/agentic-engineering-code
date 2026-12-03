"""Listing 26.1: one month of Kestrel's model calls, joined to units of work (synthetic, seed 726).

Every call record carries workload, unit id, step kind, model, tokens and cache counts, as Kestrel's spans did from
July 2029 (Chapter 22). The ledger sums cost by workload and unit, reports the share of spend on step kinds a
smaller model might carry, and reconciles the total against the vendor invoice.
"""
import random, collections
from prices import call_cost, PRICE_TABLE_VERSION

# workload: (unit of work, units in July 2030, steps per unit: (kind, model, calls, in_tokens, out_tokens, cache_share))
WORKLOADS = {
    "interactive": ("session", 1460, [("plan", "large", 6, 52000, 1500, 0.80), ("edit", "large", 34, 61000, 900, 0.86),
                                      ("search", "large", 14, 38000, 300, 0.84), ("summarise", "large", 2, 40000, 700, 0.80)]),
    "reviewer":    ("pull request", 640, [("read_diff", "large", 3, 30000, 400, 0.30), ("judge", "large", 2, 34000, 1200, 0.30),
                                          ("summarise", "large", 1, 12000, 500, 0.20)]),
    "desk":        ("dispute", 2910, [("classify", "large", 1, 9000, 60, 0.70), ("extract", "large", 3, 14000, 400, 0.65),
                                      ("reason", "large", 2, 22000, 900, 0.60), ("draft", "large", 1, 18000, 700, 0.60),
                                      ("summarise", "large", 1, 9000, 250, 0.60)]),
    "kbg":         ("item", 610, [("plan", "large", 2, 48000, 2000, 0.75), ("edit", "mid", 26, 57000, 800, 0.82),
                                  ("search", "mid", 12, 36000, 250, 0.80)]),
    "deps":        ("night", 31, [("triage", "mid", 40, 21000, 300, 0.70), ("edit", "mid", 120, 44000, 600, 0.78),
                                  ("summarise", "mid", 6, 15000, 600, 0.50)]),
    "docs":        ("night", 31, [("extract", "mid", 60, 18000, 900, 0.70), ("summarise", "mid", 10, 12000, 700, 0.60)]),
    "support":     ("ticket", 1880, [("classify", "large", 1, 8000, 40, 0.75), ("search", "large", 3, 16000, 200, 0.70),
                                     ("draft", "large", 1, 19000, 600, 0.70)]),
    "onboarding":  ("statement format", 14, [("extract", "large", 380, 26000, 1400, 0.55), ("reason", "large", 30, 30000, 1600, 0.50)]),
    "shadow":      ("diff explained", 5200, [("classify", "large", 1, 7000, 80, 0.60), ("summarise", "large", 1, 9000, 300, 0.60)]),
}
SMALL_CANDIDATE = {"classify", "extract", "search", "summarise", "triage"}
UNTRACKED_SHARE = 0.031     # calls made outside kgate (scripts, personal experiments): no spans
INVOICE_ROUNDING = 1.0

def simulate(seed=726):
    rnd = random.Random(seed); rows = []
    for wl, (unit, n, steps) in WORKLOADS.items():
        for u in range(n):
            scale = rnd.lognormvariate(0, 0.35)
            for kind, model, calls, tin, tout, share in steps:
                k = max(1, round(calls * rnd.uniform(0.7, 1.3) * (scale if wl in ("interactive", "kbg") else 1)))
                t_in = int(tin * rnd.uniform(0.8, 1.2)); t_out = int(tout * rnd.uniform(0.7, 1.3))
                read = int(t_in * share); fresh = t_in - read; write = int(fresh * 0.5)
                rows.append(dict(workload=wl, unit=f"{wl}:{u}", kind=kind, model=model, calls=k,
                                 cost=k * call_cost(model, fresh - write, t_out, read, write),
                                 tokens=k * (t_in + t_out), cached=k * read, inp=k * t_in))
    return rows

def report(rows):
    tracked = sum(r["cost"] for r in rows)
    invoice = round(tracked / (1 - UNTRACKED_SHARE) / INVOICE_ROUNDING) * INVOICE_ROUNDING
    by = collections.defaultdict(lambda: [0.0, 0, 0, 0, set()])
    for r in rows:
        b = by[r["workload"]]; b[0] += r["cost"]; b[1] += r["tokens"]; b[2] += r["cached"]; b[3] += r["inp"]; b[4].add(r["unit"])
    print(f"price table {PRICE_TABLE_VERSION}; {sum(r['calls'] for r in rows):,} calls; {len({r['unit'] for r in rows}):,} units of work")
    print(f"{'workload':12} {'unit':17} {'units':>6} {'GBP':>10} {'share':>6} {'GBP/unit':>9} {'Mtok':>8} {'cache':>6}")
    for wl, (c, t, cr, inp, us) in sorted(by.items(), key=lambda kv: -kv[1][0]):
        unit = WORKLOADS[wl][0]
        print(f"{wl:12} {unit:17} {len(us):>6} {c:>10,.0f} {c/tracked:>6.1%} {c/len(us):>9.2f} {t/1e6:>8,.0f} {cr/inp:>6.0%}")
    print(f"{'tracked':12} {'':17} {'':>6} {tracked:>10,.0f}")
    print(f"invoice (July 2030): GBP {invoice:,.0f}; residual GBP {invoice - tracked:,.0f} ({(invoice - tracked)/invoice:.1%}) -> ticket to Rahul")
    large = sum(r["cost"] for r in rows if r["model"] == "large")
    cand = sum(r["cost"] for r in rows if r["model"] == "large" and r["kind"] in SMALL_CANDIDATE)
    print(f"spend on the large model: GBP {large:,.0f} ({large/tracked:.0%}); of which on classify/extract/search/summarise/triage steps: "
          f"GBP {cand:,.0f} ({cand/tracked:.0%} of all spend)")
    kinds = collections.Counter()
    for r in rows: kinds[r["kind"]] += r["cost"]
    print("by step kind: " + ", ".join(f"{k} {v/tracked:.0%}" for k, v in kinds.most_common()))
    return by, tracked, invoice

if __name__ == "__main__":
    report(simulate())
