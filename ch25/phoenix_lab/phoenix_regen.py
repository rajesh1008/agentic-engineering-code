"""Chapter 25 Technology Homeostasis & Phoenix Architecture Regeneration Laboratory.

Demonstrates:
1. Intent as a durable asset: identical executable specification preserved across TWO distinct
   implementations:
     - Backend V1: in-memory JSON-serialised store
     - Backend V2: SQLite transactional relational store (regenerated replacement)
2. Data migration + canonical SHA-256 state-checksum reconciliation.
3. Differential semantic-equivalence verification gate refusing cutover on any discrepancy.
4. Discrete-time proportional feedback stability analysis for technology homeostasis:
   e_{t+1} = (1 - K_p) * e_t + d_t  (stable iff |1 - K_p| < 1, i.e., 0 < K_p < 2).

Offline, deterministic, Python 3.10+ standard library only.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from typing import Any, Protocol


def canonical_digest(records: list[tuple[str, int, str]]) -> str:
    norm = sorted((str(k), int(v), str(s)) for k, v, s in records)
    return sha256(json.dumps(norm, separators=(",", ":")).encode()).hexdigest()


class InvoiceStoreSpec(Protocol):
    def create(self, inv_id: str, pence: int) -> None: ...
    def mark_paid(self, inv_id: str) -> bool: ...
    def snapshot(self) -> list[tuple[str, int, str]]: ...


class InMemoryInvoiceStoreV1:
    """Gen-1 implementation backed by Python dict."""

    def __init__(self) -> None:
        self._rows: dict[str, tuple[int, str]] = {}

    def create(self, inv_id: str, pence: int) -> None:
        if pence <= 0 or inv_id in self._rows:
            raise ValueError("invalid or duplicate invoice")
        self._rows[inv_id] = (pence, "OPEN")

    def mark_paid(self, inv_id: str) -> bool:
        if inv_id not in self._rows:
            return False
        pence, st = self._rows[inv_id]
        if st != "OPEN":
            return False
        self._rows[inv_id] = (pence, "PAID")
        return True

    def snapshot(self) -> list[tuple[str, int, str]]:
        return sorted((k, v[0], v[1]) for k, v in self._rows.items())


class SqliteInvoiceStoreV2:
    """Regenerated Phoenix Gen-2 implementation backed by SQLite."""

    def __init__(self, db_path: Path, inject_bug: bool = False) -> None:
        self.db_path = Path(db_path)
        self.inject_bug = inject_bug
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS invoices(id TEXT PRIMARY KEY, pence INTEGER, status TEXT)")

    def create(self, inv_id: str, pence: int) -> None:
        if pence <= 0:
            raise ValueError("invalid invoice amount")
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("INSERT INTO invoices VALUES(?,?,?)", (inv_id, pence, "OPEN"))
        except sqlite3.IntegrityError as exc:
            raise ValueError("duplicate invoice") from exc

    def mark_paid(self, inv_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            if self.inject_bug:
                # Defective regeneration allows double-paying an already PAID invoice!
                cur = conn.execute("UPDATE invoices SET status='PAID' WHERE id=?", (inv_id,))
            else:
                cur = conn.execute("UPDATE invoices SET status='PAID' WHERE id=? AND status='OPEN'", (inv_id,))
            return cur.rowcount == 1

    def snapshot(self) -> list[tuple[str, int, str]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT id, pence, status FROM invoices ORDER BY id").fetchall()
        return [(str(r[0]), int(r[1]), str(r[2])) for r in rows]


def phoenix_regenerate_and_verify(
    v1: InvoiceStoreSpec,
    v2: InvoiceStoreSpec,
    commands: list[tuple[str, tuple[Any, ...]]],
) -> tuple[bool, dict[str, Any]]:
    """Run identical command trace against V1 & regenerated V2; admit cutover iff trace + state checksum match."""
    divergences: list[str] = []
    for idx, (op, args) in enumerate(commands):
        r1: Any
        r2: Any
        try:
            r1 = ("OK", getattr(v1, op)(*args))
        except Exception as e:
            r1 = ("ERR", type(e).__name__)
        try:
            r2 = ("OK", getattr(v2, op)(*args))
        except Exception as e:
            r2 = ("ERR", type(e).__name__)
        if r1 != r2:
            divergences.append(f"step {idx} {op}{args}: v1={r1} != v2={r2}")

    d1 = canonical_digest(v1.snapshot())
    d2 = canonical_digest(v2.snapshot())
    if d1 != d2:
        divergences.append(f"state_checksum_mismatch:{d1[:12]}!={d2[:12]}")
    return len(divergences) == 0, {"v1_digest": d1, "v2_digest": d2, "divergences": divergences}


def homeostasis_drift_trajectory(
    initial_debt: float,
    kp: float,
    drift_per_step: float,
    steps: int = 10,
) -> tuple[bool, list[float], float]:
    """Discrete-time proportional control model: e_{t+1} = (1 - kp) * e_t + drift_per_step.

    BIBO stable iff |1 - kp| < 1 (0 < kp < 2); steady-state error e* = drift_per_step / kp.
    """
    stable = abs(1.0 - kp) < 1.0
    traj = [round(initial_debt, 4)]
    e = initial_debt
    for _ in range(steps):
        e = (1.0 - kp) * e + drift_per_step
        traj.append(round(e, 4))
    steady = (drift_per_step / kp) if (stable and kp > 0) else float("inf")
    return stable, traj, round(steady, 4)
