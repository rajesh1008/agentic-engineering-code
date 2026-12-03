"""Toy slice of matching/engine.py (the 2016 code, after Tom's February split)."""
from decimal import Decimal
from posting.models import Adjustment as Adj      # 2019: aliased "to keep lines short"
from posting.api import post_adjustment


def write_off_small_remainder(inv, remainder, run_id, line_ref):
    if remainder <= Decimal("0.50"):
        Adj.objects.create(customer_id=inv.customer_id, invoice_no=inv.no, account="6990",
                           amount=remainder, posted_on=inv.due, reason="rounding write-off")


def post_tds(inv, tds, run_id, line_ref):
    return post_adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="2240", amount=tds,
                           posted_on=inv.due, idempotency_key=f"{run_id}:adj:{line_ref}", reason="TDS (MR-03)")
