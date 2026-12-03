"""Three definitions of done for KES-412, as executable checks (illustrative).

Each check takes the importer module under test and raises AssertionError (or any
exception) when the criterion fails. A gate is an ordered list of named checks.

  ticket_gate    what Sam's one-line ticket could be checked against: "it imports"
  contract_gate  Anjali's four criteria with stated counts and sums (performance is
                 timed separately in gatelab.py, not inside mutation runs)
  strong_gate    the contract gate plus the checks Priyanka added after the mutation run
  hardened_gate  the strong gate plus the one criterion its own surviving mutant pointed to
"""
import random

from fixtures import JULY_TEXT, JULY_TRUTH, LEGACY_TEXT, LEGACY_TRUTH, fmt_money

JULY_COUNT, JULY_SUM = len(JULY_TRUTH), sum(t[2] for t in JULY_TRUTH)
LEGACY_COUNT, LEGACY_SUM = len(LEGACY_TRUTH), sum(t[2] for t in LEGACY_TRUTH)


def _txns(m, text):
    fmt, txns = m.parse(text)
    return fmt, txns


# --- the ticket gate: "handle the new format" -------------------------------------------
def july_imports(m):
    fmt, txns = _txns(m, JULY_TEXT)
    assert len(txns) > 0, "no transactions"


# --- the contract gate: KES-412 acceptance criteria ---------------------------------------
def july_count_and_sum(m):
    fmt, txns = _txns(m, JULY_TEXT)
    assert len(txns) == JULY_COUNT, f"{len(txns)} transactions, expected {JULY_COUNT}"
    assert sum(t.pence for t in txns) == JULY_SUM, "July total differs from the stated sum"


def legacy_count_and_sum(m):
    fmt, txns = _txns(m, LEGACY_TEXT)
    assert len(txns) == LEGACY_COUNT, f"{len(txns)} transactions, expected {LEGACY_COUNT}"
    assert sum(t.pence for t in txns) == LEGACY_SUM, "legacy total differs from the stated sum"


# --- checks added after the mutation run ---------------------------------------------------
def rows_match_oracle(m):
    """Every row, not just the totals: date, description and signed pence."""
    for text, truth in ((JULY_TEXT, JULY_TRUTH), (LEGACY_TEXT, LEGACY_TRUTH)):
        _, txns = _txns(m, text)
        assert [tuple(t) for t in txns] == truth, "a row differs from the oracle"


def formats_are_named(m):
    assert _txns(m, JULY_TEXT)[0] == "hsbc-2026-07"
    assert _txns(m, LEGACY_TEXT)[0] == "hsbc-2025"


def unknown_header_rejected(m):
    for header in ("Date,Details,Value", "Date,Type,Description,Paid out,Paid in", ""):
        try:
            m.parse(header + "\n2026-07-01,x,1.00\n")
        except m.FormatError:
            continue
        raise AssertionError(f"accepted an unrecognized header {header!r}")


def money_is_integer_pence(m):
    rng = random.Random(412)
    for _ in range(300):
        pence = rng.randint(-10**9, 10**9)
        for thousands in (True, False):
            got = m.to_pence(fmt_money(pence, thousands))
            assert type(got) is int and got == pence, f"{fmt_money(pence)} -> {got!r}"
    for text, want in (("", 0), ("0.5", 50), ("-0.05", -5), ("12", 1200), (" 1,234.5 ", 123450)):
        got = m.to_pence(text)
        assert type(got) is int and got == want, f"{text!r} -> {got!r}, expected {want}"


def three_decimals_rejected(m):
    for text in ("1.234", "-0.001"):
        try:
            m.to_pence(text)
        except m.FormatError:
            continue
        raise AssertionError(f"accepted {text!r}")


def empty_file_rejected(m):
    """The criterion the strong gate still lacked: an empty upload is a FormatError, not a crash."""
    try:
        m.parse("")
    except m.FormatError:
        return
    raise AssertionError("an empty file did not raise FormatError")


TICKET_GATE = [july_imports]
CONTRACT_GATE = [july_count_and_sum, legacy_count_and_sum]
STRONG_GATE = CONTRACT_GATE + [rows_match_oracle, formats_are_named, unknown_header_rejected,
                               money_is_integer_pence, three_decimals_rejected]
HARDENED_GATE = STRONG_GATE + [empty_file_rejected]
GATES = {"ticket": TICKET_GATE, "contract": CONTRACT_GATE, "strong": STRONG_GATE, "hardened": HARDENED_GATE}


def run_gate(m, gate):
    """Return (passed, name of the first failing check or None)."""
    for check in gate:
        try:
            check(m)
        except Exception:  # any exception, including the mutant crashing, fails the gate
            return False, check.__name__
    return True, None
