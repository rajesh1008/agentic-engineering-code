"""Shared types for the Chapter 10 matching lab. Money is Decimal (D-01)."""
from dataclasses import dataclass, field
from decimal import Decimal

@dataclass(frozen=True)
class Customer:
    id: str
    currency: str
    charge_limit: Decimal
    tds_rate: Decimal | None = None      # percent, e.g. Decimal("2")

@dataclass(frozen=True)
class Invoice:
    id: str
    amount: Decimal                       # outstanding amount, gross
    date: str                             # ISO date
    pre_tax: Decimal | None = None

@dataclass(frozen=True)
class Payment:
    amount: Decimal
    reference: str

@dataclass
class Result:
    allocations: dict = field(default_factory=dict)    # invoice id -> Decimal
    adjustments: list = field(default_factory=list)    # (account, Decimal, invoice id)
    unapplied: Decimal = Decimal("0.00")
    held: str | None = None

    def key(self):
        return (tuple(sorted(self.allocations.items())), tuple(sorted(self.adjustments)),
                self.unapplied, self.held)
