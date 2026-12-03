"""Listing 29.3: handing agent work across the Pune-Leeds gap. Three ways to hand over a checkpoint.

Leeds engineers launch importer agents late in their day; the agents raise checkpoints through the Leeds evening and
night; Pune (4.5 or 5.5 hours ahead) has a morning review window and about four hours of overlap with Leeds.
Protocols for a checkpoint raised after the launcher has gone home:
  wait      - it waits for the launcher's next morning (no handoff)
  name-only - a named Pune receiver picks it up in the morning window, but has only the agent's conversation; they
              spend longer re-loading it and send some back to the launcher, who answers in the overlap
  contract  - a named receiver gets the launcher's contract and the agent's evidence (Alto's five questions answered)
              and becomes the accountable person; a short re-load, few sent back
Times are UK clock hours on one working day and the next. Synthetic, seeded (seed 4); every rate and duration is an
assumption written below. Kestrel Ledger is an illustrative case. Standard library only."""
import random

LEEDS_START, LEEDS_END = 9.0, 17.5          # UK hours
PUNE_WINDOW = (5.0, 6.5)                     # Pune 10:30-12:00 IST in UK winter time
OVERLAP = (9.0, 13.0)                        # about four hours both offices are working
PROTOCOLS = {  # re-load minutes (mean), share sent back to the launcher
    "wait": None,
    "name-only": (24.0, 0.35),
    "contract": (7.0, 0.06),
}


def checkpoints(n=400, seed=4):
    rng = random.Random(seed)
    # raised between 17:30 and 04:00 UK by agents launched in the Leeds afternoon
    return [17.5 + rng.uniform(0, 10.5) for _ in range(n)], rng


def run(protocol, n=400, seed=4):
    times, rng = checkpoints(n, seed)
    waits, receiver_min, back = [], 0.0, 0
    for t in times:
        if PROTOCOLS[protocol] is None:
            done = 24 + LEEDS_START + rng.uniform(0, 1.0)          # launcher, first hour next morning
        else:
            reload, p_back = PROTOCOLS[protocol]
            start = 24 + PUNE_WINDOW[0] + rng.uniform(0, PUNE_WINDOW[1] - PUNE_WINDOW[0])
            if t > 24 + PUNE_WINDOW[0]:
                start = max(start, t)
            spent = rng.expovariate(1 / reload)
            receiver_min += spent
            done = start + spent / 60
            if rng.random() < p_back:
                back += 1
                done = 24 + OVERLAP[0] + rng.uniform(0, 1.5)          # launcher answers in the overlap
        waits.append(done - t)
    waits.sort()
    return dict(p50=waits[len(waits) // 2], p90=waits[int(0.9 * len(waits))], back=back / n,
                reload=receiver_min / n)


if __name__ == "__main__":
    print("checkpoints raised after the Leeds launcher has gone home (400, synthetic)\n")
    print(f"{'protocol':10} {'wait p50':>8} {'wait p90':>8} {'sent back':>9} {'receiver re-load':>17}")
    for p in PROTOCOLS:
        r = run(p)
        print(f"{p:10} {r['p50']:7.1f}h {r['p90']:7.1f}h {r['back']:9.0%} {r['reload']:13.1f} min")
    print("\nwho is accountable when the receiver approves: wait -> launcher; name-only -> unclear (two people);"
          "\ncontract -> the receiver, recorded in the trail at handover")
