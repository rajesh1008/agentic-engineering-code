from decimal import Decimal, ROUND_HALF_UP


def quantize(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
