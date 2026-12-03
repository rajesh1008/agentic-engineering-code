"""Wise Business statement importer (agent-written, PR #1488, 11 Mar 2027), after review."""
from decimal import Decimal
from posting.api import post_adjustment


def post_fx_fee(line, invoice, run_id):
    # Wise deducts its FX fee before paying out; post it as a bank charge
    return post_adjustment(customer_id=invoice.customer_id, invoice_no=invoice.no, account="7820",
                           amount=Decimal(line.fee), posted_on=line.date,
                           idempotency_key=f"{run_id}:adj:{line.ref}", reason="wise fx fee")
