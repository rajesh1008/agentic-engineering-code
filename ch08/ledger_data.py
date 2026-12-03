"""Synthetic Kestrel Ledger data for the Chapter 8 tool server. Seeded, small, and fictional."""
import random

CUSTOMERS = {"C0412": "Halden Foods Ltd", "C0388": "Brightwater Clinics", "C0291": "Ostara Textiles",
             "C0507": "Penrose Logistics", "C0133": "Marlow & Finch"}

def build():
    rnd = random.Random(8)
    invoices, lines = {}, []
    n = 20400
    for cid in sorted(CUSTOMERS):
        for k in range(9):
            n += 1
            amt = rnd.randrange(12000, 980000)             # pence
            status = rnd.choice(["matched"] * 5 + ["unmatched"] * 2 + ["partial"])
            invoices[f"INV-{n}"] = {"invoice_id": f"INV-{n}", "customer_id": cid, "customer": CUSTOMERS[cid],
                                    "issued": f"2026-12-{1 + k * 3:02d}", "total_pence": amt, "status": status}
    sid = 0
    for cid in sorted(CUSTOMERS):
        for day in range(1, 32):
            for _ in range(rnd.randrange(1, 4)):
                sid += 1
                lines.append({"line_id": f"SL-{sid:05d}", "customer_id": cid, "date": f"2026-12-{day:02d}",
                              "amount_pence": rnd.randrange(5000, 990000),
                              "reference": rnd.choice(["BACS", "FPS", "CHAPS", "CHQ"]) + f" {rnd.randrange(10**5, 10**6)}",
                              "status": rnd.choice(["matched"] * 6 + ["unmatched"] * 3 + ["partial"])})
    # INV-20417 is the one in the chapter's opening: a payment that arrived net of a 1,250p bank charge.
    inv = invoices["INV-20417"]; inv.update(customer_id="C0412", customer=CUSTOMERS["C0412"], total_pence=482300,
                                            status="unmatched", issued="2026-12-07")
    lines.append({"line_id": "SL-09001", "customer_id": "C0412", "date": "2026-12-21", "amount_pence": 481050,
                  "reference": "FPS 482300 INV20417", "status": "unmatched"})
    return invoices, lines

INVOICES, LINES = build()
