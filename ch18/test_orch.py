"""python3 -m unittest test_orch -v : the orchestrator's own harness tests."""
import os, shutil, unittest, copy
import orch
from orch import Run, Killed, check
from ledger import Ledger
from data import customer
from onboard import ONBOARD_V1, STEPS, COMPS

class T(unittest.TestCase):
    def setUp(self):
        self.d = "work_test"; shutil.rmtree(self.d, ignore_errors=True); os.makedirs(self.d)
    def ctx(self, L, **kw):
        return {"k": "C9001:a1", "ledger": L, "data": customer("C9001", 200, 40), "gap": False, "freeze": False,
                "ambiguous": False, **kw}
    def test_v1_is_reducible_and_side_door_is_not(self):
        self.assertEqual(check(ONBOARD_V1)[1], [])
        wf = copy.deepcopy(ONBOARD_V1); wf["edges"].append(("detect_format", "reconcile", "known"))
        self.assertIn("IRREDUCIBLE", check(wf)[1][0])
    def test_resume_after_kill_at_every_tenth_backfill_call_never_duplicates(self):
        for n in range(10, 200, 10):
            L = Ledger(f"{self.d}/l{n}.db"); orch.KILL = ("backfill", n)
            R = Run(f"{self.d}/r{n}.db", ONBOARD_V1, STEPS, COMPS)
            with self.assertRaises(Killed): R.run(self.ctx(L))
            orch.KILL = None; R.close(); R = Run(f"{self.d}/r{n}.db", ONBOARD_V1, STEPS, COMPS)
            self.assertEqual(R.run(self.ctx(L)), "done"); R.close()
            r = L.report("C9001"); self.assertEqual((r["duplicated_stmt_lines"], r["active_lines"]), (0, 200)); L.close()
    def test_compensation_runs_in_reverse_and_leaves_net_zero(self):
        L = Ledger(f"{self.d}/l.db"); R = Run(f"{self.d}/r.db", ONBOARD_V1, STEPS, COMPS)
        self.assertEqual(R.run(self.ctx(L, gap=True)), "compensated")
        order = [n for (n,) in R.db.execute("SELECT node FROM events WHERE type='compensated' ORDER BY seq")]
        self.assertEqual(order, ["backfill", "expand_feed"])
        r = L.report("C9001"); self.assertEqual((r["balance_p"], r["active_lines"], r["feeds_disabled"]), (0, 0, 1))
        R.close(); L.close()

if __name__ == "__main__":
    unittest.main()
