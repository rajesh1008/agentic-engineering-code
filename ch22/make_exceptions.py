"""SYNTHETIC matching-engine exceptions for 14-18 May 2029 (Ch 21's week).

Background flags of four routine kinds arrive all week; the six C1092 flags of kind
payment_against_settled_invoice arrive with Tuesday evening's statement import (18:07).
Nobody acknowledges anything until Thursday 09:40, which is what happened in Ch 21.
"""
import csv
import random
from datetime import datetime, timedelta

KINDS = {"unmatched_receipt": 26, "short_payment": 9, "reference_not_found": 14, "duplicate_receipt": 2}

if __name__ == "__main__":
    r = random.Random(1462)
    rows = []
    for day in range(14, 19):
        for kind, per_day in KINDS.items():
            for _ in range(r.randint(per_day - 3 if per_day > 3 else 0, per_day + 3)):
                t = datetime(2029, 5, day, 6, 0) + timedelta(minutes=r.uniform(0, 13 * 60))
                ack = t + timedelta(hours=r.uniform(2, 30))
                rows.append((t, kind, f"C{r.randint(1000, 1180):04d}", ack))
    for k in range(6):
        rows.append((datetime(2029, 5, 15, 18, 7), "payment_against_settled_invoice", "C1092",
                     datetime(2029, 5, 17, 9, 40)))
    rows.sort()
    with open("fixture_exceptions_may2029.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["raised", "kind", "customer", "acknowledged"])
        for t, kind, c, ack in rows:
            w.writerow([t.isoformat(" ", "minutes"), kind, c, ack.isoformat(" ", "minutes")])
    print(f"{len(rows)} exceptions -> fixture_exceptions_may2029.csv")
