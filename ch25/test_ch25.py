import unittest, os, shutil, tempfile, json
import deadletter, warngate, regenerate, hashlib, hmac, contextlib, io
import drift, ladder, codemod, backtest_links, links, cadence, seams, horizon, datetime, characterize

class Ch25(unittest.TestCase):
    def test_drift_march_2030(self):
        s = drift.state("2030-03")
        self.assertEqual((s["pinned"], s["behind"], s["months_unsupported"]), ("4.2", 8, 47))
    def test_quadrants_cover_inventory(self):
        names = [ladder.classify(i)[2] for i in ladder.INV]
        self.assertEqual(len(names), 21); self.assertEqual(names.count("transformation"), 7)
    def test_codemod_idempotent_and_flags(self):
        d = tempfile.mkdtemp(); shutil.copytree("sample_ledgerd", d + "/s")
        self.assertEqual(codemod.run(d + "/s", True), (3, 1))
        self.assertEqual(codemod.run(d + "/s", True), (0, 1)); shutil.rmtree(d)
    def test_codemod_never_touches_other_imports(self):
        src = "import functools\nfrom django.utils.functional import lazy\n"
        self.assertEqual(codemod.rewrite(src)[0], src)
    def test_unit_tests_miss_what_backtest_finds(self):
        a, b, c, d = backtest_links.suite_result(); self.assertEqual((a, c), (b, d))
        arch = backtest_links.issued_archive()
        self.assertEqual(backtest_links.backtest(arch, "2030-07-01", "2028", (None,))["bad signature"], len(arch))
        self.assertEqual(backtest_links.backtest(arch, "2030-07-01", "2028", (None, "sha1"))["ok"], len(arch))

    def test_cadence_same_work_different_exposure(self):
        a, b, c = (cadence.run(p) for p in ("track each release", "move 6 months before support ends", "what happened"))
        self.assertEqual([len(x[0]) for x in (a, b, c)], [8, 8, 8])
        self.assertEqual([x[1] for x in (a, b, c)], [0, 0, 42])
    def test_seams_make_most_removals_local(self):
        after = [dict(i, modules=1) if any(i["id"] in v for v in seams.DECISIONS.values()) else i for i in ladder.INV]
        self.assertEqual(sum(1 for i in after if ladder.classify(i)[0] == "distributed"), 4)

    def test_horizon_fails_on_question_14_day(self):
        res = horizon.check({"python": "3.9", "django": "4.2"}, datetime.date(2030, 4, 8))
        self.assertEqual([r[3] for r in res], [-1620, -1462])

    def test_golden_files_catch_the_aggregate_default(self):
        sts = characterize.corpus(); golden = characterize.record(sts, "4.2")
        self.assertEqual(len(characterize.compare(golden, sts, "5.0")), 104)
        self.assertEqual(characterize.compare(golden, sts, "5.0", explicit_default=True), [])

    def test_deadletter_rule_raises_django_in_2028(self):
        rows = deadletter.replay()
        dj = [r for r in rows if r[0].startswith("django")]
        self.assertEqual(len(dj), 3)
        first = min(r[4] for r in dj)
        self.assertEqual(first, datetime.date(2028, 7, 15))  # 180 days after 17 Jan 2028
        raised = [r for r in rows if r[4] is not None]
        self.assertLessEqual(len(raised), 6)  # the rule fires rarely
    def test_warngate_new_and_expired_fail(self):
        d = datetime.date
        with contextlib.redirect_stdout(io.StringIO()):
            ok = warngate.gate([warngate.export_totals, warngate.link_token], d(2030, 7, 29))
            new = warngate.gate([warngate.export_totals, warngate.link_token, warngate.new_report], d(2030, 7, 29))
            old = warngate.gate([warngate.export_totals, warngate.link_token], d(2030, 10, 1))
        self.assertEqual((ok, new, old), (True, False, False))
    def _reference_module(self, normalise=False):
        def check_link(tok, today, secret):
            if normalise:
                c, i, e, s = tok.rsplit(":", 3); tok = ":".join([c, i.upper(), e, s])
            return regenerate.reference(tok, today)
        def make_link(c, i, e, secret):
            return links.make_link(c, i, e, secret, "2028")
        return {"check_link": check_link, "make_link": make_link}
    def test_backtest_accepts_reference_and_catches_case_normalising(self):
        toks = regenerate.archive()
        good = regenerate.backtest(self._reference_module(), toks)
        self.assertEqual(good["agree"], 900)
        bad = regenerate.backtest(self._reference_module(normalise=True), toks)
        self.assertLess(bad["agree"], 900)
    def test_own_token_format_passes_round_trip_fails_backtest(self):
        def make_link(c, i, e, secret):
            v = f"{c}|{i}|{e}"; return v + "|" + hmac.new(secret.encode(), v.encode(), "sha256").hexdigest()
        def check_link(tok, today, secret):
            try:
                c, i, e, s = tok.split("|")
            except ValueError:
                return "bad signature"
            if e < today: return "expired"
            ok = hmac.compare_digest(s, hmac.new(secret.encode(), f"{c}|{i}|{e}".encode(), "sha256").hexdigest())
            return "ok" if ok else "bad signature"
        mod = {"make_link": make_link, "check_link": check_link}
        self.assertTrue(regenerate.round_trip(mod))
        self.assertEqual(regenerate.backtest(mod, regenerate.archive())["agree"], 54)

if __name__ == "__main__":
    unittest.main()
