"""A hand-made case for the rule the archive never exercised (D-10): one payer, three invoices due the same day,
numbered across the 9999 -> 10000 boundary, paid in two transfers that add up to the two oldest by number."""
import harness, spec_engine

def case():
    inv = lambda n, p: {"id": f"I{n}", "number": str(n), "customer": "C1", "amount_p": p, "due": "2030-04-08", "settled": False}
    cust = {"C1": {"id": "C1", "payer_names": ["CALDERRESTAURANTS"], "fy_end": (3, 31), "account": "40999", "delay": 0}}
    lines = [{"id": f"L{k}", "payer_name": "CALDER RESTAURANTS", "payer_account": "40999", "amount_p": p,
              "reference": "", "value_date": "2030-04-10"} for k, p in ((1, 30_000), (2, 20_000))]
    return {"statement": {"id": "S-hand-d10", "tenant": "T9", "date": "2030-04-10", "lines": lines},
            "invoices": [inv(9998, 25_000), inv(9999, 25_000), inv(10000, 40_000)], "customers": cust, "habits": {}}

if __name__ == "__main__":
    c = case()
    print("2016 engine:     ", [(d["line"], d["action"], d["invoices"]) for d in harness.run_legacy(c)])
    for order in ("integer", "string"):
        s = spec_engine.load(); s["invoice_order"] = order
        print(f"v2 order={order:7s}:", [(d["line"], d["action"], d["invoices"]) for d in spec_engine.match_statement(c, s)])
