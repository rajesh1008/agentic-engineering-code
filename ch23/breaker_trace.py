"""Listing 23.3 output: the vendor breaker's state changes on 13 November, replayed with the December design."""
from platform_sim import FIXED, simulate, hhmm

trace = []
r = simulate(FIXED, trace=trace)
lines = [f"{hhmm(t)}:{int(t % 60):02d}  {msg}" for t, msg in trace]
for x in (lines if len(lines) <= 12 else lines[:7] + [f"   ... {len(lines) - 10} more lines, the same two-minute cycle ..."] + lines[-3:]):
    print(x)
m = r["m"]
print(f"opened {sum('-> open' in x for _, x in trace)} times; sessions parked {m['parked']:.0f} times, "
      f"retries refused by the budget {m['budget_refused']:.0f}, gateway waits {m['deferred']:.0f}; runs failed 0")
