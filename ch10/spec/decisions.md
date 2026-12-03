# matching/spec/decisions.md  (decision specs for matching rules v2; fictional)

D-01  Money is Decimal in minor units (ADR-0004). No float anywhere on the path.
D-02  The charge limit is a customer setting (charge_limit), compared with <=. Default GBP 15.00, INR 500.00.
D-03  TDS is computed on pre_tax, never on the gross amount, and rounded half-up to the whole rupee
      (confirmed by Sam with C0877's finance team, 2 March 2027; simplified for the book, not tax advice).
D-04  "Oldest" means earliest invoice date; ties are broken by invoice number ascending. Input order never matters.
D-05  Precedence: MR-01, MR-03, MR-02, MR-04, then MR-05/MR-06. An exact rule beats a tolerance rule: a shortfall that
      equals the TDS is TDS even when it is under the charge limit (changed 3 March 2027; v1.0 had MR-02 before MR-03).
      A payment that fits no rule is never guessed at.
D-06  A reference names an invoice when it contains an invoice number of an open invoice of the same customer.
