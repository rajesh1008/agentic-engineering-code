"""Which legacy to read next (Listing 24.10). One row per ledgerd area: how hard the business is pushing on it,
how well anyone at Kestrel understands it, and what a wrong change would cost. Inventory figures are
ILLUSTRATIVE (a model of Kestrel's March 2030 inventory, not measurements).
usage: python3 triage.py"""

# area, lines, changes in last 12 months, changes planned next 2 quarters, authors still at Kestrel (of top 3),
# share of behaviour replayable from recorded inputs, share of doc claims with citations, money path, incidents 24m
AREAS = [
    ("matching/engine.py core",      1_900,  4, 30, 0, 1.00, 0.95, True,  1),
    ("posting/legacy",               6_400, 38, 22, 1, 0.10, 0.20, True,  3),
    ("importers/csv_2017",           3_100, 19,  8, 1, 0.70, 0.35, True,  2),
    ("reports/aged_debt",            2_700, 11,  4, 2, 0.60, 0.40, False, 1),
    ("sync/vendor_accounting",       5_200, 27, 12, 0, 0.05, 0.10, False, 4),
    ("tasks/schedules",                900,  6,  2, 2, 0.00, 0.50, False, 0),
    ("ledger-web/legacy_screens",    8_800, 14,  1, 1, 0.00, 0.15, False, 0),
    ("billing/dunning",              1_600,  2,  0, 0, 0.30, 0.00, True,  0),
]

def scores(row):
    name, lines, changed, planned, present, replayable, cited, money, incidents = row
    pressure = min(1.0, (changed + 2 * planned) / 60)            # change pressure: recent plus planned, planned counts double
    understanding = (present / 3 + replayable + cited) / 3       # people, evidence, documents, equally weighted
    stakes = (2 if money else 1) * (1 + incidents / 2)            # what a wrong change costs, in relative units
    return pressure, understanding, stakes

def treatment(pressure, understanding, stakes):
    if pressure >= 0.5 and understanding < 0.5:
        return "RECON NOW" if stakes >= 2 else "recon before next big change"
    if pressure >= 0.5:
        return "characterise each change (replay gate)"
    if understanding < 0.25 and stakes >= 2:
        return "record inputs now, recon later"
    return "leave alone; watch change rate"

if __name__ == "__main__":
    rows = sorted(AREAS, key=lambda r: -(scores(r)[0] * (1 - scores(r)[1]) * scores(r)[2]))
    print(f"{'area':28s} {'lines':>6s} {'press':>6s} {'under':>6s} {'stakes':>6s} {'risk':>5s}  treatment")
    for r in rows:
        p, u, s = scores(r)
        print(f"{r[0]:28s} {r[1]:6,d} {p:6.2f} {u:6.2f} {s:6.1f} {p * (1 - u) * s:5.2f}  {treatment(p, u, s)}")
    print("risk = pressure x (1 - understanding) x stakes; inventory is illustrative")
