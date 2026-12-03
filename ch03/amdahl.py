"""Amdahl's law for a delivery pipeline: speeding up one stage of a change.

Stage hours are illustrative (Kestrel Ledger, February 2026, median change),
not measured data. Run: python3 amdahl.py
"""
STAGES = [               # (stage, median hours, accelerated by agents?)
    ("clarify intent",    6.0, False),
    ("write code",       14.0, True),
    ("wait for review",   4.0, False),
    ("review",            0.8, False),
    ("rework",            3.0, True),
    ("CI and checks",     1.5, False),
    ("wait for release",  8.0, False),
]


def total(stages, k):
    """Lead time when the accelerated stages run k times faster."""
    return sum(h / k if fast else h for _, h, fast in stages)


def amdahl(p, k):
    """Overall speedup when fraction p of the time is sped up k times."""
    return 1 / ((1 - p) + p / k)


def halve_each(stages, k):
    """Lead time if one stage (after k-times coding) were halved."""
    base = total(stages, k)
    out = []
    for i, (name, _, _) in enumerate(stages):
        s = [(n, h / 2 if j == i else h, f) for j, (n, h, f) in enumerate(stages)]
        out.append((name, base - total(s, k)))
    return sorted(out, key=lambda x: -x[1])


RHO_FEB = 0.21          # reviewer utilisation, February 2026 (illustrative)


def queue_aware(stages, k, volume):
    """Lead time when review wait grows with load as rho/(1-rho) (single-server growth).

    volume multiplies the change rate; reviewer capacity is unchanged.
    Returns (lead time h, rho) or (None, rho) when the queue is unstable.
    """
    rho = RHO_FEB * volume
    if rho >= 1:
        return None, rho
    grow = (rho / (1 - rho)) / (RHO_FEB / (1 - RHO_FEB))
    t = sum((h * grow if n == "wait for review" else h / k if f else h)
            for n, h, f in stages)
    return t, rho


def main():
    t0 = total(STAGES, 1)
    p = sum(h for _, h, f in STAGES if f) / t0
    print(f"lead time today {t0:.1f} h; share in accelerated stages p = {p:.3f}")
    print(f"{'k':>6} {'lead time h':>12} {'speedup':>8} {'Amdahl':>7}")
    for k in (1, 2, 3, 5, 10, 100):
        t = total(STAGES, k)
        print(f"{k:>6} {t:>12.1f} {t0 / t:>8.2f} {amdahl(p, k):>7.2f}")
    print(f"limit as k -> infinity: {1 / (1 - p):.2f}x")
    print("queue-aware, 10x coding, review capacity fixed:")
    t0k = total(STAGES, 1)
    for v in (1.0, 1.5, 2.0, 2.5, 2.9, 4.0, 5.0):
        t, rho = queue_aware(STAGES, 10, v)
        shown = "unstable" if t is None else f"{t:6.1f} h  speedup {t0k / t:4.2f}"
        print(f"  volume x{v:<4} review rho {rho:4.2f}  lead time {shown}")
    print("after 10x coding, hours saved by halving one stage:")
    for name, saved in halve_each(STAGES, 10):
        print(f"  {name:<17} {saved:5.1f}")


if __name__ == "__main__":
    main()
