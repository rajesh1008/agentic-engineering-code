"""The shadow night of Wed 11 - Thu 12 October 2028 at Kestrel (fictional), as data.
Durations, costs and counts are illustrative and fixed so the replay is reproducible."""

START = "22:00"          # queue released
END = "07:00"            # people arrive

RUNNERS = {               # the night pool
    "ci-runner-1": {"sandbox": "kestrel-sbx-2027.3"},
    "ci-runner-2": {"sandbox": "kestrel-sbx-2027.3"},
    "night-2":     {"sandbox": None},      # Rahul's spare VM, added on 10 Oct to get through the queue
}

ITEMS = [
    {"id": "KES-1311", "title": "Coldharbour BS CSV importer", "cust": "C1061", "runner": "ci-runner-1",
     "session_min": 47, "ci_min": 21, "ci_green": True, "cost": 3.10,
     "files": ["importers/coldharbour.py", "tests/importers/test_coldharbour.py", "tests/fixtures/coldharbour/"],
     "reconciliation": {"statements": 4, "diffs": 0}},
    {"id": "KES-1312", "title": "Pennant Bank MT940 variant", "cust": "C1066", "runner": "ci-runner-2",
     "session_min": 52, "ci_min": 21, "ci_green": True, "cost": 3.60,
     "files": ["importers/pennant.py", "importers/dates.py", "tests/importers/test_pennant.py"],
     "reconciliation": {"statements": 212, "diffs": 3},
     "harm": {"what": "dd/mm read as mm/dd for days 1-12",
              "feed_pulls": [("03:00", "C1057", 9), ("03:00", "C0877", 10), ("05:00", "C1057", 11), ("05:00", "C0877", 11)]}},
    {"id": "KES-1313", "title": "Fenwick Credit Union CSV importer", "cust": "C1070", "runner": "ci-runner-1",
     "session_min": 21, "ci_min": 0, "ci_green": False, "cost": 0.90, "files": [],
     "interrupt": "is a positive Amount money out? (sample has no Debit/Credit column)"},
    {"id": "KES-1314", "title": "Ardent Bank camt.053 variant", "cust": "C1072", "runner": "ci-runner-2",
     "session_min": 39, "ci_min": 21, "ci_green": True, "cost": 2.40,
     "files": ["importers/ardent.py", "tests/importers/test_ardent.py"],
     "hung_call_s": True, "hung_target": "statement-archive /v1/samples (verify step, no timeout)"},
    {"id": "KES-1315", "title": "Lyle & Hart CSV importer", "cust": "C1074", "runner": "night-2",
     "session_min": 44, "ci_min": 21, "ci_green": True, "cost": 2.95,
     "files": ["importers/lyle_hart.py", "tests/importers/test_lyle_hart.py", "requirements/base.txt"],
     "new_dependency": "charset-normalizer (public PyPI, published 30 h earlier; mirror holds 72 h)",
     "in_sandbox": {"new_dependency": "charset-normalizer, previous release from the mirror (public PyPI refused by egress)"},
     "reconciliation": {"statements": 5, "diffs": 0}},
    {"id": "KES-1316", "title": "Quayside Bank OFX importer", "cust": "C1075", "runner": "ci-runner-1",
     "session_min": 41, "ci_min": 21, "ci_green": True, "cost": 2.70,
     "files": ["importers/quayside.py", "tests/importers/test_quayside.py"],
     "reconciliation": {"statements": 6, "diffs": 0}},
    {"id": "deps-1012", "title": "deps loop batch: 6 patch upgrades", "cust": "-", "runner": "night-2",
     "session_min": 18, "ci_min": 21, "ci_green": True, "cost": 1.20,
     "files": ["requirements/base.txt", "requirements/lock.txt"], "new_dependency": None,
     "in_sandbox": {"new_dependency": "6 patch releases (loop PR)"}},
]

POLICY = {"sandbox_profile": "kestrel-sbx-2027.3", "external_call_timeout_s": 120, "max_attempts": 3}
