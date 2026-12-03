"""Evaluate a skill router like a classifier (Lab 6B). Standard library only.

Uses the chapter's word-overlap router (../skill_loader.py) as a stand-in for a model's judgement. The tuning set is
the twelve tasks Listing 6.2 was written against; the held-out set is twenty new requests, phrased the way Kestrel's
requesters phrase them (illustrative), that the descriptions were never adjusted to.
"""
import os, sys, itertools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import skill_loader as SL

HELD_OUT = [
    ("Write the importer for Starling's new JSON export", "add-statement-importer"),
    ("Nationwide changed their CSV header row again; parse both versions", "add-statement-importer"),
    ("Monzo statements have a new date format; add a format version", "add-statement-importer"),
    ("Why did the engine pair invoice 5512 with the wrong payment?", "investigate-rematch"),
    ("A refund got matched to last month's invoice; find out why", "investigate-rematch"),
    ("Statement line 90410 was re-paired overnight; explain the matching decision", "investigate-rematch"),
    ("Add an index on posted_at with a migration", "write-migration"),
    ("Backfill the new currency column on old Adjustment rows", "write-migration"),
    ("Drop the unused legacy_ref column safely", "write-migration"),
    ("Fees should round per line, not on the invoice total", "change-money-path"),
    ("Credit notes post twice when retried; make posting idempotent", "change-money-path"),
    ("Change the VAT calculation for reverse-charge invoices", "change-money-path"),
    ("Replace the deprecated ugettext calls before the Django upgrade", "django-upgrade-step"),
    ("Move the settings off DEFAULT_AUTO_FIELD warnings for Django 4.2", "django-upgrade-step"),
    ("We're going in circles; write a handoff and stop", "session-handoff"),
    ("Context is nearly full; hand off the session to a fresh one", "session-handoff"),
    ("A customer's October balance does not match their books; reproduce it", "kestrel-helpers"),
    ("Rebuild the ledger for account 3309 for Q3 and diff it against the statement", "kestrel-helpers"),
    ("Bump the pytest version in requirements-test.txt", None),
    ("Tidy the docstrings in the API views", None),
]


def evaluate(tasks, skills):
    rows = []
    for task, want in tasks:
        got = SL.route(task, skills)
        rows.append((task, want, got))
    return rows


def metrics(rows, names):
    """Per-skill precision and recall, plus miss (skill needed, none loaded), false fire (none needed, one loaded)
    and wrong (a different skill loaded) rates."""
    per = {}
    for n in names:
        tp = sum(1 for _, w, g in rows if w == n and g == n)
        fp = sum(1 for _, w, g in rows if g == n and w != n)
        fn = sum(1 for _, w, g in rows if w == n and g != n)
        per[n] = (tp, fp, fn)
    need = [r for r in rows if r[1]]
    none = [r for r in rows if not r[1]]
    miss = sum(1 for _, w, g in need if g is None)
    wrong = sum(1 for _, w, g in need if g and g != w)
    false = sum(1 for _, w, g in none if g)
    correct = sum(1 for _, w, g in rows if w == g)
    return dict(per=per, miss=miss, wrong=wrong, false=false, n_need=len(need), n_none=len(none),
                correct=correct, n=len(rows))


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def overlaps(skills):
    """Pairwise Jaccard overlap of the router's word sets for every pair of descriptions."""
    ws = {n: SL.words(s["meta"]) for n, s in skills.items()}
    return sorted(((jaccard(ws[a], ws[b]), a, b) for a, b in itertools.combinations(sorted(ws), 2)), reverse=True)
