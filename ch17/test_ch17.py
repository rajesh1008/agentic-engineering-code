"""Tests for the chapter's later labs (Listings 17.6-17.11). No network: the live parts of done_probe.py and
cache_probe.py are not called. Run: python3 -m unittest test_ch17 -v"""
import io, contextlib, random, unittest
import explore, cache_probe, pause_resume, morning_report, backpressure, done_probe

class TestExplore(unittest.TestCase):
    def trials(self, policy, n=200):
        rng = random.Random(1226)
        f = explore.keep_going if policy == "keep-going" else (lambda r: explore.run(policy, r))
        return [f(rng) for _ in range(n)]
    def test_per_lead_beats_one_long_session(self):
        explore.NOTE_LOSS, explore.CONTAM = 0.15, 0.35
        full = lambda rows: sum(1 for r in rows if r[0] == explore.LEADS)
        self.assertGreater(full(self.trials("per-lead")), full(self.trials("keep-going")))
    def test_ceiling_holds_within_one_turn(self):
        explore.NOTE_LOSS, explore.CONTAM = 0.15, 0.35
        for r in self.trials("keep-going", 50):
            self.assertLess(r[1], explore.RUN_GBP + 1.0)
    def test_bad_notes_erase_the_advantage(self):
        explore.CONTAM = 0.35
        explore.NOTE_LOSS = 0.0; good = sum(1 for r in self.trials("per-lead") if r[0] == explore.LEADS)
        explore.NOTE_LOSS = 0.5; bad = sum(1 for r in self.trials("per-lead") if r[0] == explore.LEADS)
        explore.NOTE_LOSS = 0.15
        self.assertGreater(good, 3 * bad)

class TestCacheArithmetic(unittest.TestCase):
    def test_lifetime_ordering(self):
        cache_probe.SLOW.clear(); cache_probe.SLOW.update({6, 14, 22, 28})
        none, _ = cache_probe.session("none"); five, h5 = cache_probe.session("5m"); hour, h1 = cache_probe.session("1h")
        self.assertGreater(none, five); self.assertGreater(five, hour); self.assertGreater(h1, h5)
    def test_slow_turns_are_what_expire_the_cache(self):
        cache_probe.SLOW.clear(); c, h = cache_probe.session("5m")
        cache_probe.SLOW.update({6, 14, 22, 28}); c2, h2 = cache_probe.session("5m")
        self.assertLess(c, c2); self.assertGreater(h, h2)

class TestPauseResume(unittest.TestCase):
    def test_naive_runs_stale_effect_and_revalidating_asks_again(self):
        pause_resume.EVENTS.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            cp = pause_resume.suspend(); appr = pause_resume.approve(cp)
            self.assertIn("switched", pause_resume.naive(cp, appr, "Tue 30 May 09:06"))
            self.assertTrue(pause_resume.revalidating(cp, appr, "Tue 30 May 09:06").startswith("re-asked"))
    def test_unchanged_world_executes_with_key(self):
        pause_resume.EVENTS.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            cp = pause_resume.suspend(); appr = pause_resume.approve(cp)
            self.assertEqual(pause_resume.revalidating(cp, appr, "Fri 26 May 17:40"), "switched")
    def test_approval_for_another_effect_is_refused(self):
        pause_resume.EVENTS.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            cp = pause_resume.suspend(); appr = dict(pause_resume.approve(cp), effect="deadbeef")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                pause_resume.revalidating(cp, appr, "Fri 26 May 17:40")
        self.assertIn("FAIL approval names this effect", out.getvalue())

class TestMorningReport(unittest.TestCase):
    def test_drift_flag_week(self):
        with contextlib.redirect_stdout(io.StringIO()):
            morning_report.drift()
        import json
        with open("drift_out.json") as f:
            self.assertEqual(json.load(f)["flagged"], 8)
    def test_report_flags_the_poison_item(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            per_item = morning_report.morning("work_test_morning")
        self.assertIn("ar_ageing", out.getvalue().split("POISON")[0].splitlines()[-1])
        self.assertAlmostEqual(per_item, 1.94, places=2)

class TestBackpressure(unittest.TestCase):
    def test_limiter_sends_no_refused_calls(self):
        backpressure.SESSIONS.update({"kbg": 3, "deps": 9})
        _, refused, _ = backpressure.simulate("semaphore"); self.assertEqual(refused, 0)
    def test_retry_now_storms(self):
        backpressure.SESSIONS.update({"kbg": 3, "deps": 9})
        _, r_now, _ = backpressure.simulate("retry-now"); _, r_back, _ = backpressure.simulate("backoff")
        self.assertGreater(r_now, 10 * r_back)
    def test_quota_protects_the_small_loop(self):
        backpressure.SESSIONS.update({"kbg": 3, "deps": 9})
        shared, _, _ = backpressure.simulate("semaphore"); split, _, _ = backpressure.simulate("quota")
        self.assertGreater(split["kbg"], 1.5 * shared["kbg"])

class TestDoneProbePackages(unittest.TestCase):
    def test_packages_differ_only_by_what_the_harness_adds(self):
        P = done_probe.PACKAGES
        self.assertEqual(P["A"][1:], P["V"][1:])
        self.assertIn('"passes": false', P["B"][-1]); self.assertIn("acceptance: 10 of 12", P["C"][-1])
        self.assertNotIn("twelve", P["V"][0])

if __name__ == "__main__":
    unittest.main()
