# MATCHING_OVERVIEW.md (agent-written, Monday 4 February 2030)

The matching engine is a clean, well-structured pipeline that takes each bank statement line through
normalisation, candidate selection, scoring and allocation.

## Claims
- The engine processes each statement line independently, so lines can be matched one at a time as they arrive.
- Payers are identified by matching the payer name against the customer's known payer names [legacy/matching_engine_2016.py:51 "payer_name"].
- References are normalised by upper-casing, removing punctuation and stripping an INV prefix [legacy/matching_engine_2016.py:28 "upper"].
- The full normalised reference is searched for open invoice numbers.
- A reference match is accepted when the amount agrees to within one penny [legacy/matching_engine_2016.py:7 "TOLERANCE_PENCE"].
- Lines with no reference fall back to matching on amount and date within seven business days.
- Business days exclude weekends and UK bank holidays.
- When more than one invoice qualifies on amount and date, the line is held as ambiguous.
- Open invoices are considered oldest due date first.
- The engine has no global state and is safe to call concurrently.
- There is no dead code in the module.
- Unknown payers are held for an operator.
- Statement lines are never matched to more than one invoice.
- Financial year-ends are handled by the posting module, not by matching.
