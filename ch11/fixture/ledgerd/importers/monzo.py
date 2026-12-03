from decimal import Decimal
from posting.api import post_adjustment


def post_card_fee(line, invoice, run_id):
    return post_adjustment(customer_id=invoice.customer_id, invoice_no=invoice.no, account="7820",
                           amount=Decimal(line.fee), posted_on=line.date,
                           idempotency_key=f"{run_id}:adj:{line.ref}", reason="monzo card fee")
