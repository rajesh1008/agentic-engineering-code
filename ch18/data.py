"""Synthetic onboarding data (fictional customers; deterministic). One customer = statement lines + open invoices."""
import random

def customer(cid="C1042", n_lines=2412, n_invoices=380, seed=18):
    rng = random.Random(f"{seed}:{cid}")
    lines = []
    for i in range(n_lines):
        month = 1 + i * 14 // n_lines                            # fourteen months of statements
        amt = rng.choice([1, 1, 1, -1]) * rng.randint(500, 250_000)  # pence; most lines are receipts
        lines.append({"stmt_id": f"NG-{month:02d}-{i:05d}", "amount_p": amt})
    receipts = [l for l in lines[max(3, n_lines - 900):] if l["amount_p"] > 0]
    invoices = [{"invoice": f"INV-{cid[1:]}-{k:04d}", "amount_p": receipts[k]["amount_p"], "stmt_id": receipts[k]["stmt_id"]}
                for k in range(min(n_invoices, len(receipts)))]
    closing_p = sum(l["amount_p"] for l in lines)               # what the customer's last CSV statement says
    return {"cid": cid, "lines": lines, "invoices": invoices, "closing_p": closing_p}

if __name__ == "__main__":
    c = customer(); print(len(c["lines"]), len(c["invoices"]), c["closing_p"])
