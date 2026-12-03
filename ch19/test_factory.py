"""Tests for the Chapter 19 factory pieces. Run: python3 -m unittest test_factory -v"""
import unittest
from factory import approval_required, chain_satisfied, gate_wait, gates_for, LEVELS
from night import ITEMS, RUNNERS, POLICY


class Factory(unittest.TestCase):
    def test_brake_drops_every_level_to_manual(self):
        for lvl in LEVELS:
            for step in ("build", "merge_new_files", "switch"):
                self.assertTrue(approval_required(lvl, step, set(), brake_on=True))

    def test_dark_never_waits_and_l2_waits_only_on_gated_steps(self):
        self.assertFalse(approval_required("L4", "switch", {"switch"}))
        self.assertTrue(approval_required("L2", "switch", {"switch"}))
        self.assertFalse(approval_required("L2", "build", {"switch"}))

    def test_one_person_cannot_fill_two_slots(self):
        ok, why = chain_satisfied(["developer", "platform"], [("anjali", "platform"), ("anjali", "platform")], "platform")
        self.assertFalse(ok); self.assertIn("double-hatting", why)

    def test_silence_is_denial(self):
        self.assertTrue(gate_wait(None, 4).startswith("denied"))

    def test_unsandboxed_runner_fails_closed_before_any_other_gate(self):
        it = dict(ITEMS[0], runner="night-2")
        g = gates_for(it, RUNNERS, POLICY)
        self.assertEqual([x[0] for x in g], ["sandbox-attestation"])

    def test_shared_surface_refuses_dark_merge(self):
        it = next(x for x in ITEMS if x["id"] == "KES-1312")
        self.assertIn(("shared-surface", "refuse"), [(a, b) for a, b, _ in gates_for(it, RUNNERS, POLICY)])


if __name__ == "__main__":
    unittest.main()
