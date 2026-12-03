"""Listing 25.10: deprecation warnings as errors, with a named allow-list (Chapter 25).

CI runs the suite with deprecation warnings recorded; any warning that is not
on the allow-list, or whose allow-list entry has passed its review date,
fails the build. The warning classes and call sites are synthetic; the
mechanism is the standard library's warnings module.
"""
import datetime as dt
import warnings


class RemovedInNextVersionWarning(DeprecationWarning):
    """Stands in for the framework's own deprecation category."""


# Synthetic code under test: three call sites that warn.
def export_totals():
    warnings.warn("api_a() is deprecated (synthetic)",
                  RemovedInNextVersionWarning, stacklevel=2)


def link_token():
    warnings.warn("api_b() is deprecated (synthetic)",
                  RemovedInNextVersionWarning, stacklevel=2)


def new_report():
    warnings.warn("api_c() is deprecated (synthetic)",
                  RemovedInNextVersionWarning, stacklevel=2)


ALLOW = [  # (message prefix, owner, rung, review by)
    ("api_a()", "Priyanka", "2030 rung", dt.date(2030, 12, 31)),
    ("api_b()", "Divya", "2030 rung", dt.date(2030, 9, 30)),
]


def gate(calls, today):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        for c in calls:
            c()
    failures = []
    for w in caught:
        msg = str(w.message)
        entry = next((a for a in ALLOW if msg.startswith(a[0])), None)
        if entry is None:
            failures.append(f"NEW      {msg}")
        elif today > entry[3]:
            failures.append(f"EXPIRED  {msg} (owner {entry[1]}, review by {entry[3]})")
        else:
            print(f"  allowed  {msg} (owner {entry[1]}, {entry[2]})")
    for f in failures:
        print(f"  FAIL     {f}")
    print(f"  -> {'FAIL' if failures else 'PASS'} ({len(caught)} warnings, {len(failures)} failing)")
    return not failures


if __name__ == "__main__":
    print("29 Jul 2030, existing code:")
    gate([export_totals, link_token], dt.date(2030, 7, 29))
    print("29 Jul 2030, a pull request adds a new call site:")
    gate([export_totals, link_token, new_report], dt.date(2030, 7, 29))
    print("1 Oct 2030, nobody has revisited the api_b entry:")
    gate([export_totals, link_token], dt.date(2030, 10, 1))
