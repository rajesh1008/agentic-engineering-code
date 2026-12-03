"""Chapter 24 Legacy Systems, Reverse Engineering & Strangler Fig Modernisation Laboratory.

Demonstrates:
1. A quirky legacy settlement engine with undocumented rules (cutoff hour, rounding, fee tiers).
2. Automated AST dependency & rule-branch extraction (architecture recovery).
3. Executable characterisation test capture & Strangler Fig shadow dual-run comparator
   measuring semantic-equivalence across representative and adversarial inputs, with automatic
   mismatch detection and safe rollback to legacy authority.

Offline, deterministic, Python 3.10+ standard library only.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Callable


# --- Legacy quirky monolith subsystem (undocumented rules to recover) ---
def legacy_settle_v1(amount_pence: int, hour_utc: int, is_weekend: bool, currency: str) -> dict[str, Any]:
    if amount_pence <= 0:
        return {"ok": False, "code": "ERR_NONPOS", "net_pence": 0, "fee_pence": 0, "bucket": "REJECT"}
    # Undocumented legacy rule 1: weekend surcharge +50p; high-value >= £500 (50000p) has 1% fee capped at 1500p
    fee = 25
    if amount_pence >= 50_000:
        fee = min(1500, (amount_pence * 1) // 100)
    if is_weekend:
        fee += 50
    # Undocumented legacy rule 2: EUR adds fixed 15p FX handling; after 17:00 UTC rolls to T+1
    if currency == "EUR":
        fee += 15
    bucket = "T+1" if (hour_utc >= 17 or is_weekend) else "T+0"
    net = max(0, amount_pence - fee)
    return {"ok": True, "code": "OK", "net_pence": net, "fee_pence": fee, "bucket": bucket}


# --- Modernised clean-architecture replacement subsystem ---
@dataclass(frozen=True)
class SettlementRequest:
    amount_pence: int
    hour_utc: int
    is_weekend: bool
    currency: str


def modern_settle_v2(req: SettlementRequest, bug_missing_eur_fee: bool = False) -> dict[str, Any]:
    if req.amount_pence <= 0:
        return {"ok": False, "code": "ERR_NONPOS", "net_pence": 0, "fee_pence": 0, "bucket": "REJECT"}
    base_fee = min(1500, req.amount_pence // 100) if req.amount_pence >= 50_000 else 25
    weekend_fee = 50 if req.is_weekend else 0
    fx_fee = 0 if bug_missing_eur_fee else (15 if req.currency == "EUR" else 0)
    total_fee = base_fee + weekend_fee + fx_fee
    bucket = "T+1" if (req.hour_utc >= 17 or req.is_weekend) else "T+0"
    return {
        "ok": True,
        "code": "OK",
        "net_pence": max(0, req.amount_pence - total_fee),
        "fee_pence": total_fee,
        "bucket": bucket,
    }


def extract_branch_inventory(source: str) -> dict[str, Any]:
    """Static AST rule-discovery helper counting decision branches and constants in legacy code."""
    tree = ast.parse(source)
    ifs = sum(1 for n in ast.walk(tree) if isinstance(n, ast.If))
    constants = sorted(
        {repr(n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, (int, str))}
    )
    return {"branch_count": ifs, "literals": constants}


class StranglerFigRouter:
    """Shadow dual-run router comparing legacy authority vs modern candidate; auto-falls back on divergence."""

    def __init__(
        self,
        legacy_fn: Callable[[int, int, bool, str], dict[str, Any]],
        modern_fn: Callable[[SettlementRequest], dict[str, Any]],
        cutover_enabled: bool = False,
    ) -> None:
        self.legacy_fn = legacy_fn
        self.modern_fn = modern_fn
        self.cutover_enabled = cutover_enabled
        self.total_calls = 0
        self.mismatches: list[dict[str, Any]] = []

    def handle(self, amount_pence: int, hour_utc: int, is_weekend: bool, currency: str) -> dict[str, Any]:
        self.total_calls += 1
        leg = self.legacy_fn(amount_pence, hour_utc, is_weekend, currency)
        mod = self.modern_fn(SettlementRequest(amount_pence, hour_utc, is_weekend, currency))
        if leg != mod:
            self.mismatches.append({"input": (amount_pence, hour_utc, is_weekend, currency), "legacy": leg, "modern": mod})
            # Automatic safety rollback to legacy authority upon any semantic divergence!
            self.cutover_enabled = False
            return leg
        return mod if self.cutover_enabled else leg

    @property
    def equivalence_rate(self) -> float:
        return round((self.total_calls - len(self.mismatches)) / max(1, self.total_calls), 6)
