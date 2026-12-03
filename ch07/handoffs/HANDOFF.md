# HANDOFF KES-603 split-remittance matching (session 2, Fri 4 Dec 2026, 17:52)
## Goal
Match split remittances (one payment, several invoices) per the KES-603 contract; feature_list.json is the scope.
## Done (verified by test, committed)
- F01 parse remittance advice: 709ecfb
- F02 remittance groups + migration 0047_remittance_group: de39e90
- F03 exact split: 33dd83b
- F04 1p tolerance per line via money.quantize(): 7804cd0
- F05 ICICI bank charge as adjustment: 75c48fe
- F06 partial payment, residual on oldest invoice: 135aa48
- F07 over-payment creates customer credit: de36698
## In progress
- F08 currency mismatch: started, not committed; the half-written file was discarded at session start.
## Decisions
- D1 ICICI bank charges on splits post to 7820 Bank Charges as an adjustment, not a shortfall (Sam Okafor, 4 Dec 2026)
- D2 partial payments settle oldest invoice first; residual stays open on the oldest unpaid (Tom Whitlock, 4 Dec 2026)
## Next
- F08, then F09 to F12 in order. Do not touch posting/migrations/0031_vat_rounding.py (applied).
## Verify
- `make test-fast -k split` then `python3 tools/recon_suite.py --statements 1140`
## Least sure about
- F04 with three-way splits where two lines round in opposite directions; only one fixture covers it.
