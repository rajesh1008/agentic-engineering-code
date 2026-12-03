**GOLDEN.** `ledgerd/matching/tolerances.py` changes only with a ticket that names the tolerance and the new value.
<!-- topic=tolerances paths=ledgerd/matching/** lock= -->
*Traces to: the March 2026 tolerance drift.*

**GOLDEN.** Money is Decimal and is rounded half-up once, at the invoice total.
<!-- topic=money-rounding paths=ledgerd/matching/** lock= -->
*Traces to: copied from kestrel-charter v1.1 "to be safe" (2025).*
