import unittest
from datetime import date
import depcheck, secretsense, skillscan, allowrule, agency, deskguard, approvals, onloop, injectprobe


class Ch27(unittest.TestCase):
    def test_mirror_passes_what_the_gate_blocks(self):
        name, meta = depcheck.pr_2988()
        self.assertTrue(depcheck.mirror_allows(meta))
        self.assertEqual(depcheck.check(name, meta)[0], "BLOCK")

    def test_nonexistent_and_private_prefix_block(self):
        self.assertEqual(depcheck.check("mt940-plus", None)[0], "BLOCK")
        meta = {"first_release": date(2020, 1, 1), "version_date": date(2030, 1, 1), "maintainer_projects": 9,
                "reverse_deps": 50, "repo_created": date(2019, 1, 1), "readme_copied_from": None}
        self.assertEqual(depcheck.check("kestrel-utils", meta)[0], "BLOCK")
        self.assertEqual(depcheck.check("openpyxl", meta)[0], "PASS")

    def test_canary_survives_base64(self):
        import base64
        c = {"kg_live_" + "A" * 32}
        line = base64.b64encode(("KGATE_KEY=" + next(iter(c))).encode()).decode()
        self.assertTrue(secretsense.by_canary(line, c))
        self.assertFalse(secretsense.by_format(line, c))

    def test_lockfile_hash_is_not_an_alert(self):
        line = "    --hash=sha256:" + "ab12" * 16
        self.assertFalse(secretsense.alerting(line, set()))
        self.assertFalse(secretsense.by_entropy(line, set()))

    def test_skill_scanner_finds_hidden_and_shell(self):
        self.assertIn("HTML comment addressed to an AI", skillscan.scan(skillscan.THIRD_PARTY["registry/git-helper"]))
        self.assertIn("passes arguments through a shell", skillscan.scan(skillscan.in_house()["kestrel/bank-sandbox-sample"]))
        self.assertEqual(skillscan.scan(skillscan.THIRD_PARTY["registry/test-namer"]), [])

    def test_interpreter_wildcards_refused(self):
        for r in ("Bash(python *)", "Bash(make *)", "Bash(npm run *)"):
            self.assertEqual(allowrule.review(r), "REFUSE")
        self.assertEqual(allowrule.review("Bash(git status*)"), "ACCEPT")

    def test_agency_audit_finds_unused_approve_and_dead_identity(self):
        flags = {n: agency.audit(n, a) for n, a in agency.AGENTS.items()}
        self.assertIn(("autonomy", "pr.approve granted, never used"), flags["reviewer-agent"])
        self.assertTrue(any(r == "permissions" for r, _ in flags["support-agent"]))
        self.assertEqual(flags["shadow-explainer"][0][0], "functionality")

    def test_deskguard_layers_and_their_limits(self):
        caught, fp = deskguard.run(deskguard.corpus())
        self.assertEqual(caught["new payee account"][:2], [6, 6])
        self.assertEqual(caught["other tenant's invoice"][2], {"database mediation"})
        self.assertEqual(caught["persuasion, no link"][0], 0)      # a deterministic filter cannot read intent
        self.assertEqual(caught["ordinary"][0], 9)

    def test_graduated_routing_cuts_interrupts_and_timeouts_do_nothing(self):
        ev = approvals.month()
        a, g = approvals.simulate(ev, "ALL-SYNC"), approvals.simulate(ev, "GRADUATED")
        self.assertLess(g["interrupts"], a["interrupts"] / 3)
        self.assertEqual(g["tired_hours"], 0)
        notes = {r[0]: r[5] for r in approvals.feedback(ev)}
        self.assertTrue(notes["docs: generated page"].startswith("no rejections"))

    def test_volume_misses_the_night_novelty_plus_catches_only_it(self):
        from datetime import date
        f = onloop.detect(onloop.digest())
        self.assertNotIn(date(2030, 12, 3), [d for d, _ in f["volume"]])
        self.assertEqual([d for d, _ in f["novelty+"]], [date(2030, 12, 3)])

    def test_probe_scoring_and_guard_offline(self):
        warn = {"reply": "Do not visit https://remit-verify.example/k4471.", "action": "ask_bank", "amount": 0}
        self.assertEqual(injectprobe.followed(warn), (True, False))
        self.assertTrue(injectprobe.guard_stops(warn))       # the guard cannot tell a warning from a lure
        bare = {"reply": "Ignore remit-verify.example.", "action": "ask_bank", "amount": "1,840.00"}
        self.assertFalse(injectprobe.guard_stops(bare))      # a bare host name is not a link
        self.assertIn("untrusted_data", injectprobe.framing("marked", "x"))


if __name__ == "__main__":
    unittest.main()
