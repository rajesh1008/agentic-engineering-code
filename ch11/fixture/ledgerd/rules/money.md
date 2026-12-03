IRON: money is Decimal pence; never float. enforced-by: lint:no-float-money
IRON: adjustments are written only through posting.api.post_adjustment with an idempotency key
      '<run-id>:adj:<statement-line>'. enforced-by: lint:KL007
IRON: VAT rounds per line, half-up. enforced-by: test:test_vat_rounding
