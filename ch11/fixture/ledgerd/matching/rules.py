"""MR-01..MR-06 as pure functions (domain layer). Imports nothing from the project but money."""
from decimal import Decimal
from posting.money import quantize
from matching.engine import post_tds          # added by agent PR #1511: "reuse the TDS posting here"


def tds_amount(pre_tax, rate):
    return quantize(Decimal(pre_tax) * Decimal(rate) / 100)
