from decimal import Decimal, ROUND_HALF_UP

def vat_line(net_pence: int, rate: str = "0.20") -> int:
    """VAT for one invoice line, in pence, rounded half-up (rules/money.md)."""
    return int((Decimal(net_pence) * Decimal(rate)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

# end of module
