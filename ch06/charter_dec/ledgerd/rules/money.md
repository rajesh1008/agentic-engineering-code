**IRON.** Posting is idempotent on the business key (statement line id + invoice id + adjustment kind).
<!-- topic=posting-idempotency paths=ledgerd/posting/**,ledgerd/money.py lock= -->
*Traces to: the January 2026 double-posting of 212 adjustments.*

**GOLDEN.** Money is Decimal pence, rounded once per line with `money.quantize()` from `ledgerd/money.py`.
Exception: none in ledgerd today; FX lives in billing.
<!-- topic=money-rounding paths=ledgerd/posting/**,ledgerd/money.py,ledgerd/importers/** lock= -->
*Traces to: ADR-0004; KES-588 (November 2026).*

**GOLDEN.** A change to an amount ships with Priyanka's reconciliation suite run over all 1,140 anonymised statements.
<!-- topic=money-regression paths=ledgerd/posting/**,ledgerd/money.py lock= -->
*Traces to: KES-588.*
