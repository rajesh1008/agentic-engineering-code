import unittest
from datetime import datetime

from desk_sim import fixed, run
from find_waste import pagination, prefix_churn
from telemetry import ListExporter, Tracer, VirtualClock, trace_id_for
from traces import Forest

LO, HI = datetime(2029, 7, 2), datetime(2029, 7, 6)


class Spans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spans = run(first=LO, last=HI)[0]
        cls.clean = run(fixed(timestamp_from=None, page50_from=None, kbg_day_from=None), first=LO, last=HI)[0]

    def test_one_trace_per_dispute_and_tree_is_whole(self):
        f = Forest(self.spans)
        for r in f.roots:
            self.assertEqual(r["trace_id"], trace_id_for(r["attributes"]["kestrel.dispute.id"]))
            for d in f.descendants(r):
                self.assertEqual(d["trace_id"], r["trace_id"])
                p = f.by_id[d["parent_span_id"]]
                self.assertTrue(p["start_ns"] <= d["start_ns"] <= d["end_ns"] <= p["end_ns"])

    def test_semconv_names_and_required_attributes(self):
        for s in self.spans:
            a = s["attributes"]
            op = a["gen_ai.operation.name"]
            if op == "chat":
                self.assertEqual(s["name"], f"chat {a['gen_ai.request.model']}")
                self.assertIn("gen_ai.provider.name", a)
                self.assertGreaterEqual(a["gen_ai.usage.input_tokens"],
                                        a["gen_ai.usage.cache_read.input_tokens"] + a["gen_ai.usage.cache_write.input_tokens"])
                self.assertGreaterEqual(a["gen_ai.usage.output_tokens"], a["gen_ai.usage.reasoning.output_tokens"])
            elif op == "execute_tool":
                self.assertEqual(s["name"], f"execute_tool {a['gen_ai.tool.name']}")
            elif op == "invoke_agent":
                self.assertEqual(s["name"], f"invoke_agent {a['gen_ai.agent.name']}")

    def test_waste_finder_is_quiet_on_a_clean_week(self):
        kinds = [k for k, *_ in prefix_churn(self.clean)] + [k for k, *_ in pagination(self.clean, Forest(self.clean))]
        self.assertEqual(kinds, ["ok"])

    def test_waste_finder_flags_the_changes(self):
        kinds = {k for k, *_ in prefix_churn(self.spans)} | {k for k, *_ in pagination(self.spans, Forest(self.spans))}
        self.assertTrue({"PREFIX_CHURN"} <= kinds)


class Tracing(unittest.TestCase):
    def test_errors_are_recorded_and_reraised(self):
        exp, clock = ListExporter(), VirtualClock()
        tr = Tracer("t", clock, exp)
        with self.assertRaises(TimeoutError):
            with tr.span("execute_tool ledger_lines", trace_id=trace_id_for("D-1")):
                raise TimeoutError("ledger API")
        self.assertEqual(exp.spans[0]["attributes"]["error.type"], "TimeoutError")
        self.assertTrue(exp.spans[0]["status"].startswith("ERROR"))


if __name__ == "__main__":
    unittest.main()
