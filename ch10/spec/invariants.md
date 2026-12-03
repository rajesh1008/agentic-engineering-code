# matching/spec/invariants.md  (properties every result must satisfy; fictional)

I-1  Conservation: allocations + unapplied == payment amount, to the penny.
I-2  No over-settlement: for every invoice, allocation + adjustments against it <= its outstanding amount.
I-3  A held payment posts nothing: no allocations, no adjustments, no unapplied cash.
I-4  Adjustments go only to 7820 (MR-02) or 2240 (MR-03), and only against an invoice that the result settles in full.
I-5  Determinism: the same payment and invoices, in any order, give the same result.
I-6  TDS (D-03, D-05): when a TDS customer's referenced payment is short by exactly pre_tax x rate, rounded half-up
     to the whole rupee, that amount is posted to 2240; nothing else is ever posted to 2240.
