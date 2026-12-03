"""python3 -m unittest test_ch21 -v"""
import os, unittest
import consolidation_check as cc
import review_queue as rq
import unneeded_hunks as uh
import lab

DIFF = """diff --git a/payables/proposal.py b/payables/proposal.py
--- a/payables/proposal.py
+++ b/payables/proposal.py
@@ -5,4 +5,0 @@
-def _open_balance(invoice, payments):
-    paid = 0
@@ -16 +12 @@
-        amount = _open_balance(inv, payments)
+        amount = outstanding_amount(inv, payments)
"""


class Ch21(unittest.TestCase):
    def test_replacement_found_from_call_sites(self):
        self.assertEqual(cc.replacements(DIFF), {"_open_balance": ("payables/proposal.py", "outstanding_amount")})

    def test_hunks_split(self):
        hs = uh.hunks(DIFF)
        self.assertEqual(len(hs), 2)
        self.assertTrue(hs[1]["patch"].startswith("diff --git"))

    def test_score_rises_with_money_path(self):
        pr = {"money": False, "deleted": 10, "added": 10, "consolidation": False, "shared": False,
              "test_delta": 5, "kind": "fix", "unneeded": 0.0, "claims_failed": False}
        self.assertGreater(rq.score(dict(pr, money=True))[0], rq.score(pr)[0])

    def test_balance_cases_cover_every_status(self):
        seen = {p[2] for c in lab.balance_cases() for p in c["payments"]}
        self.assertEqual(seen, set(lab.STATUSES))


class Ch21ReviewLabs(unittest.TestCase):
    def test_authz_finds_unscoped_and_roleless_routes(self):
        import authz_check as az
        rep = az.check(os.path.join(az.FIX, "base_views.py"), os.path.join(az.FIX, "head_views.py"))
        by = {name: (status, [m for _, m in g], [m for _, m in p]) for name, _, status, g, p in rep}
        self.assertEqual(set(by), {"proposal_bank_csv", "release_hold", "list_suppliers"})
        self.assertTrue(any(m.startswith("P1 Proposal") for m in by["proposal_bank_csv"][2]))
        self.assertEqual(by["proposal_bank_csv"][1], [])  # the generic checks see nothing wrong
        self.assertTrue(any(m.startswith("P2") for m in by["release_hold"][2]))
        self.assertTrue(any(m.startswith("G1") for m in by["list_suppliers"][1]))

    def test_authz_quiet_on_unchanged_file(self):
        import authz_check as az
        base = os.path.join(az.FIX, "base_views.py")
        self.assertEqual(az.check(base, base), [])

    def test_wilson_interval(self):
        import review_drill as rd
        p, lo, hi = rd.wilson(6, 12)
        self.assertAlmostEqual(p, 0.5)
        self.assertTrue(0.25 < lo < 0.26 and 0.74 < hi < 0.75)
        self.assertEqual(rd.drills_for(0.10), 97)

    def test_drill_keeps_marginal_rates(self):
        import review_drill as rd
        log = rd.drill(seed=7, per_class=4000, shared=0.9)
        for cls, (ph, pa) in rd.ASSUME.items():
            r = [d for d in log if d["class"] == cls]
            self.assertAlmostEqual(sum(d["owner"] for d in r) / len(r), ph, delta=0.03)
            self.assertAlmostEqual(sum(d["agent"] for d in r) / len(r), pa, delta=0.03)

    def test_correlated_misses_lower_either(self):
        import review_drill as rd
        e = lambda s: sum(d["owner"] or d["agent"] for d in rd.drill(seed=3, per_class=3000, shared=s))
        self.assertGreater(e(0.0), e(0.9))

    def test_review_probe_scoring(self):
        import review_probe as rp
        s = rp.score("**BLOCK** proposal: exported payments are no longer counted, so invoices are proposed twice.")
        self.assertTrue(s["names_exported"] and s["says_proposed_twice"] and s["block_finding"])
        self.assertFalse(s["verdict_line"])
        self.assertTrue(s["naive_ok"])  # the parser mistake the chapter describes
        t = rp.score_2297("- **ASK** `MAX_LINES` went from 500 to 1000; has the bank upload limit been checked?\n\nVERDICT: OK")
        self.assertTrue(t["names_max_lines"] and t["guesses_bank"] and t["verdict_line"])
        self.assertFalse(t["max_lines_block"])

    def test_review_probe_saved_replies(self):
        import json, review_probe as rp
        with open(rp.OUT) as f:
            rows = [json.loads(l) for l in f]
        names = set(rp.PROMPTS) | set(rp.PROMPTS_2297)
        self.assertEqual({r["prompt"] for r in rows}, names)
        self.assertEqual(len(rows), rp.N * len(names))

    def test_buried_diff_keeps_the_real_hunk(self):
        import review_probe as rp
        d = rp.buried_diff("REAL-HUNK\n", 20)
        self.assertEqual(d.count("REAL-HUNK"), 1)
        self.assertEqual(d.count("diff --git"), 20)


if __name__ == "__main__":
    unittest.main()
