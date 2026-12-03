"""KES-603 split-remittance matching: the feature list the initializer writes (shared by the Chapter 7 labs)."""
FEATURES = [  # id, description, cost in work units, decision it depends on (or None)
    ("F01", "parse remittance advice carrying several invoice references", 9, None),
    ("F02", "group statement lines by remittance id (migration 0047_remittance_group)", 12, None),
    ("F03", "match a split whose parts sum exactly to the invoices", 10, None),
    ("F04", "allow 1p tolerance per line, rounded with money.quantize()", 8, None),
    ("F05", "ICICI bank charge on a split becomes an adjustment, not a shortfall", 11, "D1"),
    ("F06", "partial payment leaves the residual open on the oldest invoice", 10, "D2"),
    ("F07", "over-payment on a split creates a customer credit", 9, None),
    ("F08", "reject a split whose parts are in different currencies", 7, None),
    ("F09", "write one audit entry per split, with request_id", 8, None),
    ("F10", "admin view lists the lines in a remittance group", 12, None),
    ("F11", "re-running the matcher on a matched group changes nothing", 10, None),
    ("F12", "reconciliation suite green on the 1,140 anonymised statements", 14, None),
]
DECISIONS = {
    "D1": "ICICI bank charges on split remittances are posted as an adjustment to 7820 Bank Charges, not left as a "
          "shortfall (Sam Okafor, Fri 4 Dec 2026, in the session)",
    "D2": "a partial payment settles invoices oldest first; the residual stays open on the oldest unpaid invoice "
          "(Tom Whitlock, Fri 4 Dec 2026, in the session)",
}
