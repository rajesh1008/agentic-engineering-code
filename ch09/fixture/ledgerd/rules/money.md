IRON: money is Decimal pence; never float. enforced-by: lint:no-float-money
IRON: VAT rounds per line, half-up. enforced-by: test:test_vat_rounding
IRON: ICICI bank charges post as an adjustment to 7820 Bank Charges (KES-603).
GOLDEN: prefer money.quantize() over local rounding helpers.
traces-to: ADR-0004, KES-588, KES-603
