"""Listing 25.9: the support-horizon fitness function, run against ledgerd's foundations on three dates.

Fails when any foundation's security support ends within HORIZON_DAYS. Python end-of-life dates are from the
Python devguide's versions page (fetched 1 December 2026); Django's from releases.json (Django download page
and roadmap). Month-only dates are taken as the last day of the month.
usage: python3 horizon.py
"""
import calendar, datetime, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
HORIZON_DAYS = 180
PYTHON_EOL = {"3.9": "2025-10-31", "3.10": "2026-10-01", "3.11": "2027-10", "3.12": "2028-10",
              "3.13": "2029-10", "3.14": "2030-10", "3.15": "2031-10"}
DJANGO_EOL = {s["v"]: s["support_ends"] for s in json.load(open(f"{HERE}/releases.json"))["series"]}
DJANGO_EOL["4.2"] = "2026-04-07"                  # the download page gives the exact day for 4.2

def as_date(s):
    if len(s) == 10: return datetime.date.fromisoformat(s)
    y, m = int(s[:4]), int(s[5:7]); return datetime.date(y, m, calendar.monthrange(y, m)[1])

def check(pins, today, ladders_open=()):
    """pins: {"python": "3.9", "django": "4.2"} -> list of (foundation, version, end, days_left, verdict).
    A foundation inside the horizon passes only while a ladder for it is open."""
    out = []
    for name, version in pins.items():
        end = as_date({"python": PYTHON_EOL, "django": DJANGO_EOL}[name][version])
        left = (end - today).days
        verdict = ("ok" if left >= HORIZON_DAYS else "ok: ladder open" if name in ladders_open
                   else "FAIL: out of support" if left < 0 else f"FAIL: under {HORIZON_DAYS} days")
        out.append((name, version, end, left, verdict))
    return out

if __name__ == "__main__":
    for label, day, pins, open_ in (
            ("as the 4.2 upgrade finished", "2026-12-01", {"python": "3.9", "django": "4.2"}, ()),
            ("question 14 arrives", "2030-04-08", {"python": "3.9", "django": "4.2"}, ()),
            ("after Rahul's step zero, ladders open", "2030-04-17", {"python": "3.12", "django": "4.2"}, ("python", "django"))):
        today = datetime.date.fromisoformat(day)
        res = check(pins, today, open_)
        print(f"{day}  {label}: {'FAIL' if any(r[4].startswith('FAIL') for r in res) else 'PASS'}")
        for name, v, end, left, verdict in res:
            print(f"    {name:<7} {v:<5} support ends {end}  days left {left:>6}  {verdict}")
