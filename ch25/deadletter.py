"""Listing 25.8: replay the v2 dead-letter rule over 2028-2030 (Chapter 25).

Rule (v2 loop): every item has an owner on arrival; over 90 days it heads the
morning report; over 180 days the owner raises it at Friday steering with a
plan or a written risk acceptance. The arrival and resolution times of the
non-Django items are synthetic (seeded); the three Django items are the ones
the chapter describes, with illustrative arrival days.
"""
import datetime as dt
import random

START, END = dt.date(2028, 1, 1), dt.date(2030, 4, 8)
DJANGO = [("django 6.2", dt.date(2028, 1, 17)),
          ("django 2028", dt.date(2028, 2, 7)),
          ("django 2029", dt.date(2029, 1, 22))]


def synthetic_items(seed=2030):
    rng = random.Random(seed)
    items, day = [], START
    while day < END:
        day += dt.timedelta(days=rng.expovariate(1 / 24))  # about 15 a year
        # most items are decided within weeks; a few linger
        age = rng.choice([7, 14, 21, 35, 49, 63]) if rng.random() < 0.85 \
            else rng.randint(95, 260)
        items.append((f"pkg-{len(items) + 1:02d}", day, day + dt.timedelta(days=age)))
    return [i for i in items if i[1] < END]


def replay():
    items = synthetic_items() + [(n, a, None) for n, a in DJANGO]
    rows = []
    for name, arrived, resolved in items:
        top = arrived + dt.timedelta(days=90)
        steer = arrived + dt.timedelta(days=180)
        until = resolved or END
        rows.append((name, arrived, until, top if top < until else None,
                     steer if steer < until else None))
    return rows


def main():
    rows = replay()
    print(f"items arriving {START} to {END}: {len(rows)} "
          f"(3 Django, {len(rows) - 3} other, synthetic)")
    print("half-year   arrived  reached-90d  raised-at-steering  open-at-end")
    halves = [(dt.date(y, m, 1), dt.date(y + (m == 7), 1 if m == 7 else 7, 1))
              for y in (2028, 2029, 2030) for m in (1, 7)][:5]
    for lo, hi in halves:
        hi = min(hi, END)
        arr = sum(lo <= r[1] < hi for r in rows)
        t90 = sum(r[3] is not None and lo <= r[3] < hi for r in rows)
        t180 = sum(r[4] is not None and lo <= r[4] < hi for r in rows)
        open_ = sum(r[1] < hi and (r[2] >= hi or r[2] == END) for r in rows)
        label = f"{lo.year}H{1 if lo.month == 1 else 2}" + ("*" if hi == END else "")
        print(f"{label:<11} {arr:>7}  {t90:>11}  {t180:>18}  {open_:>11}")
    print("* to 8 Apr 2030; open = arrived and not yet acted on at the end of the period")
    print("Django items under the rule:")
    for name, arrived, until, top, steer in rows[-3:]:
        steer += dt.timedelta(days=(4 - steer.weekday()) % 7)  # next Friday
        print(f"  {name:<12} arrived {arrived}  heads report {top}  "
              f"first Friday steering {steer:%a %d %b %Y}  ({(END - steer).days} days before 8 Apr 2030)")


if __name__ == "__main__":
    main()
