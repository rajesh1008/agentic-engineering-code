## match
The matching engine's pairing of one statement line to one invoice.
Code: `ledgerd/matching/engine.py`
Not: matched (the customer-visible status); pair, paired (old wording in 2023 docs).

## adjustment
A new journal line that corrects an earlier posted line. Never an edit.
Code: `ledgerd/posting/models.py`
Not: correction, fix-up, edit.

## statement line
One row of a bank statement after import, with amount in Decimal pence and a value date.
Code: `ledgerd/importers/registry.py`
Not: transaction (the bank's word, which includes rows we drop), entry.

## posting
Writing journal lines for an adjustment or a match. Idempotent on the business key.
Code: `ledgerd/posting/services.py`
Not: booking, booking date (a bank field).

## credit note
An invoice with a negative total that a customer's finance team issues to reverse part of an earlier invoice.
Code: `ledgerd/posting/models.py`
Not: refund (money moved), adjustment.
