---
paths: ["ledgerd/importers/**", "tests/fixtures/statements/**"]
---
# Importer conventions
- One module per bank format version: importers/<bank>/<bank>_<yyyy>_<mm>.py.
- Register the module in importers/registry.py under the key <bank>_<yyyy>_<mm>. Never rename existing keys.
- Every new format needs a fixture under tests/fixtures/statements/<bank>/ and a test that parses it end to end.
- Keep the previous format's test. Customers upload old statements for months after a bank changes format.
- Stream files over 20,000 rows with importers.base.iter_rows(); never read the whole file into memory.
- Column names are matched case-insensitively after stripping whitespace and BOM characters.
- Dates in statements are parsed with the bank's declared format, never with dateutil's guesser.
- Negative amounts may arrive as "-12.50", "(12.50)" or "12.50 DR"; use importers.base.parse_amount().
