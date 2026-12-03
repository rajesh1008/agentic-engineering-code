"""Listing 26.4: a shadow evaluation of a small model on the extraction step (amount, currency, date, reference, payer
from a remittance advice or statement line), with adoption thresholds
(synthetic, seed 1408). The candidate saw recorded lines from 14 onboarded formats; nothing it said reached a customer.

Accuracies per slice are assumptions for the lab, not measurements of any real model.
"""
import random
from prices import call_cost

SLICES = {  # slice: (lines, p_correct large, p_correct small, latency_ms large, latency_ms small)
    "single currency, clean ref": (1900, 0.995, 0.993, 2100, 380),
    "multi-currency":             (380, 0.985, 0.962, 2300, 410),
    "split pair (netted)":        (240, 0.958, 0.861, 2600, 450),
    "18-char truncated ref":      (310, 0.968, 0.955, 2200, 400),
    "cheque / manual":            (170, 0.976, 0.970, 2200, 390),
}
TOKENS_IN, TOKENS_OUT = 2_600, 180
THRESH = {"overall_ratio": 0.95, "slice_floor_points": 3.0, "cost_cut": 0.50, "latency_cut": 0.30}

def shadow(seed=1408):
    rnd = random.Random(seed); rows = {}
    for s, (n, pl, ps, ll, ls) in SLICES.items():
        L = sum(rnd.random() < pl for _ in range(n)); S = sum(rnd.random() < ps for _ in range(n))
        rows[s] = (n, L, S, ll, ls)
    return rows

def decide(rows, route_to_large=()):
    N = sum(r[0] for r in rows.values()); L = sum(r[1] for r in rows.values())
    S = sum((r[1] if s in route_to_large else r[2]) for s, r in rows.items())
    cl = N * call_cost("large", TOKENS_IN, TOKENS_OUT)
    cs = sum(r[0] * call_cost("large" if s in route_to_large else "small", TOKENS_IN, TOKENS_OUT) for s, r in rows.items())
    lat_l = sum(r[0] * r[3] for r in rows.values()) / N
    lat_s = sum(r[0] * (r[3] if s in route_to_large else r[4]) for s, r in rows.items()) / N
    floors = {s: 100 * ((r[1] if s in route_to_large else r[2]) - r[1]) / r[0] for s, r in rows.items()}
    checks = {"overall accuracy >= 95% of baseline": S / L >= THRESH["overall_ratio"],
              "no slice more than 3 points below baseline": min(floors.values()) >= -THRESH["slice_floor_points"],
              "cost cut >= 50%": 1 - cs / cl >= THRESH["cost_cut"],
              "latency cut >= 30%": 1 - lat_s / lat_l >= THRESH["latency_cut"]}
    return dict(rows=rows, routed=route_to_large, N=N, acc_l=L / N, acc_s=S / N, cost_l=cl, cost_s=cs, lat_l=lat_l, lat_s=lat_s, floors=floors, checks=checks)

def show(d, title):
    print(title)
    print(f"  accuracy large {d['acc_l']:.1%}  candidate {d['acc_s']:.1%}  (ratio {d['acc_s']/d['acc_l']:.3f})")
    print(f"  cost for {d['N']:,} lines: large GBP {d['cost_l']:.2f}  candidate GBP {d['cost_s']:.2f}  ({1-d['cost_s']/d['cost_l']:.0%} cut)")
    print(f"  mean latency large {d['lat_l']:.0f} ms  candidate {d['lat_s']:.0f} ms  ({1-d['lat_s']/d['lat_l']:.0%} cut)")
    for s, f in d["floors"].items():
        n, L, S = d["rows"][s][:3]; diff = (L if s in d["routed"] else S) - L
        print(f"    {s:28} {f:+6.1f} points vs large ({diff:+d} of {n} lines){'  [routed to large]' if s in d['routed'] else ''}")
    for k, v in d["checks"].items(): print(f"  [{'pass' if v else 'FAIL'}] {k}")

def crossover(monthly_fixed_gbp=2_400.0):
    per_line_api = call_cost("small", TOKENS_IN, TOKENS_OUT); per_line_large = call_cost("large", TOKENS_IN, TOKENS_OUT)
    print(f"\nself-hosting a small model at GBP {monthly_fixed_gbp:,.0f}/month (GPU, ops time) breaks even against:")
    print(f"  the managed small model at {monthly_fixed_gbp/per_line_api:,.0f} lines/month (GBP {per_line_api*1000:.3f} per 1,000 lines)")
    print(f"  the large model at {monthly_fixed_gbp/per_line_large:,.0f} lines/month (GBP {per_line_large*1000:.2f} per 1,000 lines)")

if __name__ == "__main__":
    rows = shadow()
    show(decide(rows), "candidate on every slice:")
    show(decide(rows, route_to_large=("split pair (netted)",)), "\ncandidate with split pairs routed to the large model:")
    show(decide(rows, route_to_large=("split pair (netted)", "cheque / manual")), "\nsplit pairs and cheques routed to the large model:")
    crossover()
