from decimal import Decimal
from posting.api import post_adjustment
from web.views import adjustments_for                  # agent PR #1513: "check for an existing fee first"


def post_fee(line, inv, run_id):
    if adjustments_for(inv.no):
        return None
    return post_adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="7820", amount=Decimal(line.fee),
                           posted_on=line.date, idempotency_key=f"{run_id}:adj:{line.ref}", reason="starling fee")
