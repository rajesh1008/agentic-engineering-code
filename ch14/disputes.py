"""Synthetic balance disputes for Chapter 14 (fictional; seeded). A dispute is a set of FACTS (each with a source and
an owning specialist) and the RULE that explains the balance. The correct explanation needs every relevant fact;
drop one, or let two agents assume different values for it, and the explanation goes wrong."""
import hashlib

RULES = {  # Chapter 10's matching rules, abbreviated
    "MR-01": "exact reference match",
    "MR-02": "bank charge within limit posted to 7820",
    "MR-03": "TDS on pre-tax amount posted to 2240",
    "MR-05": "partial payment settles the oldest invoice first",
    "MR-06": "remainder left unapplied",
}
SPECIALISTS = ["statement_reader", "ledger_reader", "rules_explainer"]


def u(*key):
    h = hashlib.sha256(":".join(map(str, key)).encode()).hexdigest()
    return int(h[:13], 16) / float(1 << 52)


def make_disputes(n, seed="oct"):
    out = []
    for i in range(n):
        did = f"D-{2200 + i}"
        rule = ["MR-02", "MR-03", "MR-05", "MR-05", "MR-06", "MR-01"][int(u(seed, did, "rule") * 6)]
        facts = {
            "payment_lines": ("statement_reader", 1 + int(u(seed, did, "lines") * 3)),
            "short_by_pence": ("statement_reader", int(u(seed, did, "short") * 60000)),
            "open_invoices": ("ledger_reader", 1 + int(u(seed, did, "inv") * 4)),
            "prior_adjustment": ("ledger_reader", u(seed, did, "adj") < .3),
            "currency": ("statement_reader", "INR" if rule == "MR-03" else "GBP"),
        }
        # facts that decide the rule: the explainer must see them, with the values the owners found
        decisive = {"MR-02": ["short_by_pence", "currency"], "MR-03": ["currency", "short_by_pence"],
                    "MR-05": ["payment_lines", "open_invoices"], "MR-06": ["payment_lines", "open_invoices", "prior_adjustment"],
                    "MR-01": ["payment_lines"]}[rule]
        branch = u(seed, did, "branch") < .35   # customer adds a second question mid-thread
        out.append({"id": did, "rule": rule, "facts": facts, "decisive": decisive, "branch": branch})
    return out
