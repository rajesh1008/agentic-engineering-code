"""Tests for Chapter 29 listings. Run: python3 -m unittest test_ch29 -v"""
import unittest

import ladder
import supervise


class TestSupervise(unittest.TestCase):
    def test_limits_differ_by_kind_of_work(self):
        solo = [supervise.simulate(n, "importer features (solo)") for n in range(1, 8)]
        auto = [supervise.simulate(n, "deps and docs (autopilot)") for n in range(1, 8)]
        self.assertEqual(supervise.limit(solo), 3)
        self.assertEqual(supervise.limit(auto), 5)

    def test_one_agent_is_always_read(self):
        self.assertEqual(supervise.simulate(1, "importer features (solo)")["unread"], 0)

    def test_trail_shows_fast_approvals_past_three(self):
        rows = {k: fast for k, _, _, fast, _ in supervise.from_trail(supervise.divya_trail())}
        self.assertGreater(rows[5], 4 * rows[3])


class TestLadder(unittest.TestCase):
    def test_old_posting_asks_for_no_harness_or_intent(self):
        h = ladder.tag(ladder.POSTINGS["Kestrel, Software Engineer (2026 ladder)"])
        self.assertEqual((h["harness"], h["intent"]), (0, 0))

    def test_loop_gap_is_governance(self):
        self.assertEqual(ladder.coverage(ladder.LOOP)[1], ["governance"])

    def test_halo_panel_is_flagged_and_gates_bind(self):
        cands, raters = ladder.panel()
        alphas = {r: ladder.cronbach_alpha([[s[c] for c in ladder.COMPETENCIES] for _, s in sc])
                  for r, sc in raters.items()}
        self.assertGreater(alphas["visiting"], 0.95)
        self.assertLess(alphas["tom"], 0.95)
        rows = {r[0]: r for r in ladder.decide(cands, raters)}
        self.assertFalse(rows["C03"][3])


class TestQueueLadderLoop(unittest.TestCase):
    def test_rotation_spreads_load_and_survives_absence(self):
        import review_queue as rq
        q1 = rq.simulate(*rq.SCENARIOS["Q1: two trusted (as audited)"])
        rot = rq.simulate(*rq.SCENARIOS["rotation of four (from 14 Apr)"])
        q1_away = rq.simulate(*rq.SCENARIOS["Q1 + Tom away a fortnight"])
        rot_away = rq.simulate(*rq.SCENARIOS["rotation + two away (Aug)"])
        self.assertLess(rot["top_share"], 0.35)
        self.assertGreater(q1["top_share"], 0.6)
        self.assertLess(rot["fast"], q1["fast"])
        self.assertLess(rot_away["late"], q1_away["late"] / 2)

    def test_ownership_flags_the_payables_matching_seam(self):
        import ownership
        worst = ownership.check(ownership.trail())[0]
        self.assertEqual(worst[:2], ("matching", "payables"))
        self.assertLess(worst[3] / worst[2], 0.5)

    def test_defect_fall_is_not_significant_but_fast_approvals_are(self):
        import ladder_effect as le
        self.assertGreater(le.binom_two_sided(6, 15), 0.5)
        d, lo, hi = le.two_prop(441, 6208, 158, 6036)
        self.assertLess(hi, 0)

    def test_contract_handoff_beats_name_only(self):
        import handoff
        w, n, c = (handoff.run(p) for p in ("wait", "name-only", "contract"))
        self.assertLess(c["p50"], n["p50"])
        self.assertLess(n["p50"], w["p50"])
        self.assertLess(c["back"], 0.1)

    def test_hires_needed(self):
        import loop_check
        self.assertEqual(loop_check.hires_needed(0.3), 85)


if __name__ == "__main__":
    unittest.main()
