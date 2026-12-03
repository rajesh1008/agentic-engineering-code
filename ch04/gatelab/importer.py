"""Toy HSBC statement importer for the Chapter 4 gate lab (Kestrel KES-412, illustrative).

Reads the 2025 three-column format and the July 2026 six-column format. Money is
integer pence throughout; no floating point. This is the code the done-gates in
gates.py judge and the code mutate.py seeds faults into.
"""
import csv
import io
from typing import NamedTuple

LEGACY_HEADER = ("Date", "Description", "Amount")
JULY_HEADER = ("Date", "Type", "Description", "Paid out", "Paid in", "Balance")


class FormatError(ValueError):
    """The file is not a statement this importer recognizes."""


class Txn(NamedTuple):
    date: str
    description: str
    pence: int


def detect_format(header_row):
    cells = tuple(c.strip() for c in header_row)
    if cells == LEGACY_HEADER:
        return "hsbc-2025"
    if cells == JULY_HEADER:
        return "hsbc-2026-07"
    raise FormatError(f"unrecognized header: {cells!r}")


def to_pence(text):
    """'1,234.56' -> 123456, '-12.3' -> -1230, '' -> 0. Rejects more than two decimals."""
    t = text.strip().replace(",", "")
    if not t:
        return 0
    negative = t.startswith("-")
    if negative:
        t = t[1:]
    pounds, _, pence = t.partition(".")
    if len(pence) > 2:
        raise FormatError(f"more than two decimal places: {text!r}")
    pence = (pence + "00")[:2]
    value = int(pounds or "0") * 100 + int(pence)
    if negative:
        return -value
    return value


def parse(text):
    """Return (format name, list of Txn). Blank lines are ignored."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise FormatError("empty file")
    fmt = detect_format(rows[0])
    out = []
    for row in rows[1:]:
        if not row or all(not c.strip() for c in row):
            continue
        if fmt == "hsbc-2025":
            date, description, amount = row
            out.append(Txn(date, description, to_pence(amount)))
        else:
            date, _type, description, paid_out, paid_in, _balance = row
            out.append(Txn(date, description, to_pence(paid_in) - to_pence(paid_out)))
    return fmt, out
