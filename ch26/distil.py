"""What a distilled extraction model would cost to own, against consuming the vendor's small tier (Listing 26.8).
Every price and volume is ILLUSTRATIVE (Kestrel's November 2030 estimate); token prices come from prices.py.
usage: python3 distil.py"""
import prices

CALL_IN, CALL_OUT = 1_800, 250            # tokens per extraction call (statement page in, fields out)
NOW_CALLS = 160_000                       # extraction calls per month, November 2030
MONTHS = 24
PERSON_GBP_H = 55                         # loaded cost of an engineer-hour

def consume(calls):
    return MONTHS * calls * prices.call_cost("small", CALL_IN, CALL_OUT)

def distil(calls, examples=20_000, check_share=0.10, gpu_h=40, gpu_gbp_h=3.0, host_gbp_month=2_400,
           redistil_every=6, eval_h=24, ops_h_month=12):
    teacher = examples * prices.call_cost("large", CALL_IN, CALL_OUT)        # teacher labels the training set
    checking = examples * check_share * 2 / 60 * PERSON_GBP_H               # people check 10%, two minutes each
    train = gpu_h * gpu_gbp_h + eval_h * PERSON_GBP_H                        # one training run and its evaluation
    rounds = 1 + (MONTHS - 1) // redistil_every                             # a new base model or new formats: redo it
    one_round = teacher + checking + train
    running = MONTHS * (host_gbp_month + ops_h_month * PERSON_GBP_H)          # serving is fixed, whatever the volume
    return rounds * one_round, running, rounds

if __name__ == "__main__":
    per_call = prices.call_cost("small", CALL_IN, CALL_OUT)
    print(f"vendor small tier: GBP {per_call * 1000:.3f} per 1,000 calls; {NOW_CALLS:,} calls/month now")
    print(f"{'volume':>8s} {'consume 24m':>12s} {'distil: build':>14s} {'run':>9s} {'total':>9s}  cheaper")
    for mult in (1, 5, 20, 60, 120):
        calls = NOW_CALLS * mult
        c = consume(calls); build, run, rounds = distil(calls)
        print(f"{mult:>6d}x {c:12,.0f} {build:14,.0f} {run:9,.0f} {build + run:9,.0f}  {'distil' if build + run < c else 'consume'}")
    build, run, rounds = distil(NOW_CALLS)
    breakeven = (build + run) / (MONTHS * per_call)
    print(f"re-distillation rounds in {MONTHS} months: {rounds}; break-even at about {breakeven:,.0f} calls/month "
          f"({breakeven / NOW_CALLS:.0f}x today)")
