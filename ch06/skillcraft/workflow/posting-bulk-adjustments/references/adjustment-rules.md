# Adjustment rules
- Amounts are strings of pence-precise decimals ("12.40"), never floats.
- Every adjustment has a unique `key` (idempotency key): `<invoice>-<reason>-<yyyymmdd>`.
- `reason` is one of: WRITE_OFF, REMATCH, FEE_CORRECTION.
- A write-off may not exceed the invoice's open balance.
- The batch total must equal the `expected_total` agreed with finance.
