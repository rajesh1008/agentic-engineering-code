"""Deterministic synthetic statements with an independent oracle (illustrative data).

Each fixture is generated from integer pence, so the expected transactions are known
without running the importer: the gate compares the importer against this ground truth,
not against its own earlier output.
"""
import random

from importer import LEGACY_HEADER, JULY_HEADER


def fmt_money(pence, thousands=True):
    sign = "-" if pence < 0 else ""
    p = abs(pence)
    pounds = f"{p // 100:,}" if thousands else str(p // 100)
    return f"{sign}{pounds}.{p % 100:02d}"


def _amounts(rng, n):
    out = []
    for _ in range(n):
        size = rng.choice([1, 10, 100, 1000, 10000, 250000])
        out.append(rng.randint(1, 99) * size // 10 + rng.randint(0, 99) * (size > 10))
    return out


def legacy_statement(n=180, seed=2025):
    """2025 format: one signed Amount column."""
    rng = random.Random(seed)
    lines = [",".join(LEGACY_HEADER)]
    truth = []
    for i, a in enumerate(_amounts(rng, n)):
        pence = a if rng.random() < 0.35 else -a
        date = f"2025-{1 + i % 12:02d}-{1 + i % 28:02d}"
        desc = f"LEGACY PAYEE {i:03d}"
        lines.append(f'{date},{desc},"{fmt_money(pence)}"')
        truth.append((date, desc, pence))
    return "\n".join(lines) + "\n", truth


def july_statement(n=212, seed=202607, blank_every=50):
    """July 2026 format: Paid out / Paid in columns, a running balance, and the odd blank line."""
    rng = random.Random(seed)
    lines = [",".join(JULY_HEADER)]
    truth = []
    balance = 1_000_000
    for i, a in enumerate(_amounts(rng, n)):
        paid_in = rng.random() < 0.35
        pence = a if paid_in else -a
        balance += pence
        date = f"2026-07-{1 + i % 28:02d}"
        desc = f"PAYEE {i:03d}"
        out_col = "" if paid_in else f'"{fmt_money(a)}"'
        in_col = f'"{fmt_money(a)}"' if paid_in else ""
        lines.append(f'{date},{"CR" if paid_in else "DD"},{desc},{out_col},{in_col},"{fmt_money(balance)}"')
        truth.append((date, desc, pence))
        if blank_every and (i + 1) % blank_every == 0:
            lines.append(",,,,,")
    return "\n".join(lines) + "\n", truth


LEGACY_TEXT, LEGACY_TRUTH = legacy_statement()
JULY_TEXT, JULY_TRUTH = july_statement()
