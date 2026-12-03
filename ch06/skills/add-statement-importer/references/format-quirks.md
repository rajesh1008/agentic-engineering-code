# Known statement-format quirks

| Bank | Format | Version | Date format | Sign convention | Header rows | Notes |
|---|---|---|---|---|---|---|
| HSBC | MT940 | 2023-09 | YYYY-MM-DD | CR/DR suffix | 2 | BOM at start |
| HSBC | CSV | 2024-08 | DD-MMM-YY | CR/DR suffix | 0 | quoted amounts |
| Barclays | CAMT.053 | 2023-03 | DD-MMM-YY | debits negative | 4 | merged description cells |
| Barclays | CSV | 2024-11 | YYYY-MM-DD | CR/DR suffix | 0 | quoted amounts |
| Lloyds | MT940 | 2023-12 | MM/DD/YYYY | CR/DR suffix | 2 | merged description cells |
| NatWest | XLSX | 2023-06 | DD-MMM-YY | separate debit/credit columns | 6 | merged description cells |
| NatWest | CAMT.053 | 2024-07 | MM/DD/YYYY | separate debit/credit columns | 1 | thousands separator in amounts |
| Santander | CAMT.053 | 2023-08 | DD/MM/YYYY | debits positive | 0 | BOM at start |
| Revolut Business | XLSX | 2023-03 | DD/MM/YYYY | debits positive | 2 | merged description cells |
| Starling | XLSX | 2023-04 | DD/MM/YYYY | CR/DR suffix | 4 | BOM at start |
| Monzo Business | XLSX | 2023-05 | MM/DD/YYYY | debits positive | 1 | thousands separator in amounts |
| Metro | XLSX | 2023-08 | DD/MM/YYYY | CR/DR suffix | 5 | quoted amounts |
| TSB | XLSX | 2023-01 | DD-MMM-YY | separate debit/credit columns | 5 | BOM at start |
| TSB | MT940 | 2024-09 | MM/DD/YYYY | debits positive | 0 | trailing summary row |
| TSB | MT940 | 2025-03 | DD/MM/YYYY | debits negative | 5 | quoted amounts |
| Nationwide | MT940 | 2023-05 | MM/DD/YYYY | debits positive | 2 | quoted amounts |
| HDFC | CAMT.053 | 2023-04 | YYYY-MM-DD | debits negative | 1 | quoted amounts |
| ICICI | MT940 | 2023-06 | YYYY-MM-DD | CR/DR suffix | 0 | value date differs from booking date |
| ICICI | MT940 | 2024-03 | DD-MMM-YY | debits negative | 1 | thousands separator in amounts |
| Axis | CSV | 2023-07 | DD-MMM-YY | debits positive | 1 | quoted amounts |
| Axis | XLSX | 2024-11 | MM/DD/YYYY | debits negative | 6 | trailing summary row |
| Kotak | CAMT.053 | 2023-08 | YYYY-MM-DD | separate debit/credit columns | 5 | merged description cells |
| SBI | CSV | 2023-01 | MM/DD/YYYY | CR/DR suffix | 3 | BOM at start |
| SBI | CAMT.053 | 2024-08 | DD-MMM-YY | separate debit/credit columns | 4 | BOM at start |
| SBI | MT940 | 2025-11 | DD-MMM-YY | CR/DR suffix | 1 | merged description cells |
| Yes Bank | MT940 | 2023-05 | MM/DD/YYYY | debits negative | 1 | value date differs from booking date |
| Yes Bank | MT940 | 2024-08 | DD-MMM-YY | debits positive | 0 | value date differs from booking date |
| Yes Bank | CAMT.053 | 2025-02 | MM/DD/YYYY | debits positive | 2 | thousands separator in amounts |
| IDFC First | CAMT.053 | 2023-12 | MM/DD/YYYY | separate debit/credit columns | 2 | merged description cells |
| Wise | CSV | 2023-08 | MM/DD/YYYY | separate debit/credit columns | 5 | value date differs from booking date |
| Wise | CSV | 2024-04 | DD/MM/YYYY | debits negative | 4 | BOM at start |
| Wise | MT940 | 2025-08 | DD-MMM-YY | separate debit/credit columns | 0 | BOM at start |
| Tide | CAMT.053 | 2023-04 | MM/DD/YYYY | CR/DR suffix | 6 | quoted amounts |
| Tide | CSV | 2024-09 | DD-MMM-YY | separate debit/credit columns | 2 | BOM at start |
| Tide | CAMT.053 | 2025-08 | YYYY-MM-DD | CR/DR suffix | 1 | trailing summary row |
