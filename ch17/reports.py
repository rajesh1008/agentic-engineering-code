"""The 61 reports in Kestrel's reporting/ module (fictional), as the simulators see them.
Each report needs a number of agent turns to migrate from the 2018 kreports templates to ReportSpec. A few have a
defect that unit tests do not reveal and only the snapshot comparison (old output vs new output, 1,140 statements)
catches. One, ar_ageing, can never pass in the sandbox: its old snapshot depends on today's date."""
import random

NAMES = ("ar_ageing vat_summary credit_note_register unmatched_lines bank_charges_7820 daily_cash "
         "customer_statement supplier_statement remittance_groups tds_deductions").split()

def reports(seed=17):
    rng = random.Random(seed)
    out = []
    for i in range(61):
        name = NAMES[i] if i < len(NAMES) else f"report_{i:02d}"
        turns = rng.randint(8, 30)
        hidden = rng.random() < 0.13          # unit tests pass, snapshot comparison fails on the first try
        out.append({"name": name, "turns": turns, "hidden": hidden, "poison": name == "ar_ageing"})
    rng.shuffle(out)                          # the order in reporting/registry.py
    return out
