import unittest, io, contextlib, copy
import corpus, replay, spec_engine, perline_jan, cite_check, harness

CASES = corpus.build()
GOLD = replay.load_gold(CASES)

def diffs(candidate, cases=CASES, gold=GOLD):
    return [r for r in replay.replay(cases, gold, candidate) if not r[1]]

class TestCh24(unittest.TestCase):
    def test_archive_is_deterministic(self):
        again = corpus.build()
        self.assertEqual([harness.case_key(c) for c in again[:50]], [g["key"] for g in GOLD[:50]])

    def test_regenerated_engine_matches_legacy_everywhere(self):
        spec = spec_engine.load()
        self.assertEqual(diffs(lambda c: spec_engine.match_statement(c, spec)), [])

    def test_intended_change_only_moves_holiday_cases(self):
        spec = spec_engine.load(); spec["amount_only"]["calendar"] = "full"
        causes = {r[2] for r in diffs(lambda c: spec_engine.match_statement(c, spec))}
        self.assertEqual(causes, {"holiday calendar"})

    def test_january_prototype_breaks_groups(self):
        causes = [r[2] for r in diffs(perline_jan.run)]
        self.assertGreater(causes.count("payer-day group"), 500)

    def test_cite_check_counts_uncited_claims(self):
        with contextlib.redirect_stdout(io.StringIO()):
            out = cite_check.check("reports/overview_jan.md")
        self.assertEqual(out["uncited"], 11)

    def test_group_rule_is_pinned_by_held_out_year(self):
        import mutate_spec
        hc, hg = mutate_spec.held_out(CASES, GOLD)
        s = copy.deepcopy(spec_engine.load()); s["payer_day_group"]["enabled"] = False
        self.assertTrue(diffs(lambda c: spec_engine.match_statement(c, s), hc, hg))

    def test_shadow_with_one_snapshot_leaves_only_signed_calendar(self):
        import shadow, random
        v2 = spec_engine.load(); v2["amount_only"]["calendar"] = "full"; v2["invoice_order"] = "integer"
        queue, _, _ = shadow.compare(shadow.shadow_cases(), v2, True, random.Random(830))
        self.assertTrue(queue)
        self.assertEqual({q[3] for q in queue}, {"D-08 calendar (signed)"})

    def test_hand_made_case_pins_string_ordering(self):
        import order_case
        c = order_case.case(); legacy = [d["action"] for d in harness.run_legacy(c)]
        s = spec_engine.load(); s["invoice_order"] = "string"
        self.assertEqual(legacy, [d["action"] for d in spec_engine.match_statement(c, s)])
        s["invoice_order"] = "integer"
        self.assertNotEqual(legacy, [d["action"] for d in spec_engine.match_statement(c, s)])

    def test_triage_puts_posting_legacy_first(self):
        import triage
        top = max(triage.AREAS, key=lambda r: (lambda p, u, st: p * (1 - u) * st)(*triage.scores(r)))
        self.assertEqual(top[0], "posting/legacy")

    def test_effect_shape_ignores_ids_and_order_but_not_commit_boundaries(self):
        import effects
        from posting import legacy_post, agent_refactors
        d = {"line": "L1", "customer": "C1", "invoices": ["I1"], "amount_p": 1037}
        base = effects.shape(effects.run(legacy_post.post_match, d))
        self.assertEqual(base, effects.shape(effects.run(agent_refactors.tidy, d)))
        self.assertNotEqual(base, effects.shape(effects.run(agent_refactors.notify_after_commit, d)))
        self.assertNotEqual(base, effects.shape(effects.run(agent_refactors.round_half_up, d)))

if __name__ == "__main__":
    unittest.main()
