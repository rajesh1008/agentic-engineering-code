"""ledger-web API views (adapter)."""
from posting.models import Adjustment                 # read-only listing; still a reach past the seam
from matching.rules import tds_amount


def adjustments_for(invoice_no):
    return [a for a in Adjustment.objects.rows if a["invoice_no"] == invoice_no]
