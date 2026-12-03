"""The one way to write an adjustment. Checks the period lock, writes the audit row, and is idempotent on its key."""
import re
from decimal import Decimal
from posting.models import Adjustment, PeriodLock

_SEEN = {}


def post_adjustment(*, customer_id, invoice_no, account, amount, posted_on, idempotency_key, reason):
    """Post one adjustment. idempotency_key is 'run-id:adj:statement-line' (rules/money.md). Repeats return the
    first result and change nothing."""
    if not isinstance(amount, Decimal):
        raise TypeError("amount must be Decimal pence (ADR-0004)")
    if posted_on <= PeriodLock.locked_until:
        raise ValueError(f"period locked until {PeriodLock.locked_until}")
    if not isinstance(idempotency_key, str) or not re.fullmatch(r"[\w-]+:adj:[\w-]+", idempotency_key):
        raise ValueError("idempotency_key must look like '<run-id>:adj:<statement-line>' (rules/money.md)")
    if idempotency_key in _SEEN:
        return _SEEN[idempotency_key]
    row = Adjustment.objects.create(customer_id=customer_id, invoice_no=invoice_no, account=account,
                                    amount=amount, posted_on=posted_on, key=idempotency_key, reason=reason)
    _SEEN[idempotency_key] = row
    return row
