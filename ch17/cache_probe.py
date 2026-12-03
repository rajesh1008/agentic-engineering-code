"""Listing 17.8: the prompt cache has a lifetime, and long sessions outlive it.

Part 1 (live, four calls): a stable prefix of about 3,900 tokens (kbg's charter digest) sent with cache_control.
  call 1 writes the cache; call 2 reads it; call 3 puts a timestamp at the top of the prefix (every byte after it
  changes, so nothing matches); call 4 repeats call 1 and still reads, because the original entry is alive.
  Needs ANTHROPIC_API_KEY. Prints only the usage fields the API returns.
Part 2 (arithmetic): one kbg session of 30 turns whose tool calls sometimes wait longer than five minutes
  (the full reporting suite). Published multipliers: cache write 1.25x base input (5-minute lifetime) or 2x
  (1-hour), cache read 0.1x. The lifetime runs from the start of the request that last used the entry. Prices are
  Kestrel's assumed £2.40 per million input tokens. Run: python3 cache_probe.py   (python3 cache_probe.py --no-live)"""
import sys, datetime
from cost_model import PRICE_IN, PRICE_OUT, FIXED, PER_TURN_OUT

RULES = [f"R{n:03d}. " + t for n, t in enumerate([
    "Work on exactly one report per session; the report name is given in the first user message.",
    "Read work/KES-1204/PROGRESS.md and the last twenty commits before editing anything.",
    "Never edit files under tests/snapshots/; the snapshot index is a shared seam owned by a person.",
    "Never change reporting/base.py or reporting/registry.py; ask through PROGRESS.md if you think you must.",
    "A ReportSpec declares columns, grouping, totals and formatting; it never performs I/O.",
    "Money is Decimal with two places, rounded half-even, and currency codes are ISO 4217.",
    "Dates in reports are the statement date, never today's date; pass the date in explicitly.",
    "End the session with a commit or a revert; never leave uncommitted changes.",
    "Do not mark an item as passing; the harness runs the snapshot comparison and decides.",
    "Keep each commit to one report and its spec; the message is 'migrate <report> to ReportSpec'.",
], start=1)]
CHARTER = ("kbg charter digest for KES-1204 (reporting migration). The rules below apply to every session.\n" +
           "\n".join(RULES) + "\n\nReport catalogue (name: module, owner, statement fields used):\n" +
           "\n".join(f"report_{i:02d}: reporting/finance/report_{i:02d}.py, owner priyanka, fields: date, amount, "
                     f"currency, counterparty, reference, status, ageing_bucket, vat_code" for i in range(1, 61)))

def live():
    import llm
    def call(system_text, user):
        _, u = llm.ask([{"type": "text", "text": system_text, "cache_control": {"type": "ephemeral"}}], user, 700)
        return u
    stamp = "Current time: " + datetime.datetime(2028, 4, 24, 9, 31, 7).isoformat() + "\n"
    calls = [("1 first call (writes)", CHARTER, "Item: report_12. Reply with the item name only."),
             ("2 same prefix (reads)", CHARTER, "Item: report_13. Reply with the item name only."),
             ("3 timestamp at the top", stamp + CHARTER, "Item: report_14. Reply with the item name only."),
             ("4 original prefix again", CHARTER, "Item: report_15. Reply with the item name only.")]
    print(f"Part 1, live ({llm.MODEL}): usage fields returned by the API")
    print(f"  {'call':<26} {'input':>6} {'cache write':>11} {'cache read':>10}")
    for name, sysx, user in calls:
        u = call(sysx, user)
        print(f"  {name:<26} {u['input_tokens']:>6} {u['cache_creation_input_tokens']:>11} {u['cache_read_input_tokens']:>10}")

TURNS, GROWTH = 30, 2_400
SLOW = {6, 14, 22, 28}          # turns that run the full reporting suite before the next request (ASSUMED 6.5 min)
def gaps():
    """Seconds from the start of request t to the start of request t+1: model time plus tool time."""
    return [20 + (390 if t in SLOW else 45) for t in range(TURNS)]

def session(mode):
    """mode: none | 5m | 1h. Returns (£ input, cache hit share of input tokens)."""
    write_x = {"none": 1.0, "5m": 1.25, "1h": 2.0}[mode]
    ttl = {"none": 0, "5m": 300, "1h": 3600}[mode]
    ctx, cached, cost, hit_tok, all_tok, since = FIXED + 2_000, 0, 0.0, 0, 0, None
    for t, gap in enumerate(gaps()):
        alive = mode != "none" and since is not None and since <= ttl
        read = cached if alive else 0
        fresh = ctx - read
        cost += (read * 0.1 + fresh * write_x) * PRICE_IN / 1e6 + PER_TURN_OUT * PRICE_OUT / 1e6
        hit_tok += read; all_tok += ctx
        cached = ctx if mode != "none" else 0
        ctx += GROWTH; since = gap
    return cost, hit_tok / all_tok

if __name__ == "__main__":
    if "--no-live" not in sys.argv:
        live(); print()
    print(f"Part 2, arithmetic: one 30-turn session; turns {sorted(SLOW)} wait 6.5 min for the full suite (ASSUMED)")
    print(f"  {'cache':<34} {'£ per session':>13} {'hit share':>9}")
    base = None
    for mode, label in (("none", "no caching"), ("5m", "5-minute lifetime (write 1.25x)"), ("1h", "1-hour lifetime (write 2x)")):
        c, h = session(mode); base = base or c
        print(f"  {label:<34} {c:>13.2f} {h:>9.0%}")
    SLOW.clear()
    c5, h5 = session("5m")
    print(f"  {'5-minute, suite moved to the harness':<34} {c5:>13.2f} {h5:>9.0%}")
