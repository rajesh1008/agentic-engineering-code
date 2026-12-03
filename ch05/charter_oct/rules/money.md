---
paths: ["ledgerd/posting/**", "ledgerd/matching/**", "ledgerd/*/migrations/**"]
---
# Money rules (iron laws, re-asserted after every compaction)
1. Amounts are Decimal. A float anywhere in posting/ or matching/ is a defect, even in a test.
2. Rounding happens once, at the line, with money.quantize() (ROUND_HALF_EVEN), never on totals.
3. A posted journal line is immutable. Corrections are new lines that reference the original by id.
4. Never edit an applied migration (see MIGRATIONS_APPLIED.txt). Add a new migration instead.
5. Any change to matching/tolerances.py needs a ticket that names the tolerance and the new value.
