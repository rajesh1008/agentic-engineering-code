"""Automated tests for Chapter 22 Observability, AgentOps and SRE Laboratory.

Run: python3 -m unittest -v test_agentops_otel
"""
from __future__ import annotations

import unittest

from agentops_otel import (
    InstrumentedToolService,
    LocalOtlpCollector,
    burn_rate,
    hours_to_exhaust_budget,
    multi_window_page_alert,
    redact_pii,
    run_observable_agent_request,
)


class TestAgentOpsOtelLab(unittest.TestCase):
    def setUp(self) -> None:
        self.collector = LocalOtlpCollector()
        self.tool_svc = InstrumentedToolService(self.collector)

    def tearDown(self) -> None:
        self.tool_svc.close()
        self.collector.close()

    def test_01_w3c_traceparent_and_pii_redaction_across_loopback_http(self):
        tid, code, ok = run_observable_agent_request(
            self.collector,
            self.tool_svc.url,
            "INV-2201",
            note="contact alice@kestrel.example using Bearer secret_tok_991",
        )
        self.assertEqual((code, ok), (200, True))
        chain = self.collector.reconstruct_causal_chain(tid)
        self.assertEqual(len(chain), 2)
        self.assertEqual(chain[0]["service"], "kestrel-orchestrator")
        self.assertEqual(chain[1]["service"], "kestrel-tool-service")
        self.assertEqual(chain[1]["parent_span_id"], chain[0]["span_id"])
        # Verify privacy redaction stripped both email and bearer token before storage
        note_attr = chain[1]["attributes"]["tool.note"]
        self.assertNotIn("alice@kestrel.example", note_attr)
        self.assertNotIn("secret_tok_991", note_attr)
        self.assertIn("[REDACTED_EMAIL]", note_attr)
        self.assertIn("Bearer [REDACTED]", note_attr)

    def test_02_controlled_dependency_outage_causal_reconstruction_and_recovery(self):
        self.tool_svc.inject_outage = True
        tid_fail, code_fail, ok_fail = run_observable_agent_request(self.collector, self.tool_svc.url, "INV-2202")
        self.assertEqual((code_fail, ok_fail), (503, False))
        chain = self.collector.reconstruct_causal_chain(tid_fail)
        self.assertEqual(len(chain), 2)
        self.assertEqual(chain[0]["status"], "ERROR")
        self.assertEqual(chain[1]["status"], "ERROR")
        self.assertEqual(chain[1]["attributes"]["http.status_code"], 503)

        # Recover dependency and confirm fresh trace returns OK
        self.tool_svc.inject_outage = False
        tid_ok, code_ok, ok_ok = run_observable_agent_request(self.collector, self.tool_svc.url, "INV-2202")
        self.assertEqual((code_ok, ok_ok), (200, True))
        self.assertEqual(self.collector.reconstruct_causal_chain(tid_ok)[0]["status"], "OK")

    def test_03_google_sre_burn_rate_and_multi_window_alerting(self):
        # 99.9% SLO -> error budget = 0.001; 1.44% error rate => 14.4x burn => 50 hours to exhaust 30-day budget
        b = burn_rate(0.0144, 0.999)
        self.assertAlmostEqual(b, 14.4, places=6)
        self.assertAlmostEqual(hours_to_exhaust_budget(b, 30.0), 50.0, places=6)
        # Fires page alert only when BOTH 1h and 5m windows exceed 14.4x burn
        self.assertTrue(multi_window_page_alert(err_1h=0.015, err_5m=0.016))
        # Recovers quickly (stops paging) once 5m error rate drops below threshold
        self.assertFalse(multi_window_page_alert(err_1h=0.015, err_5m=0.0005))
        self.assertEqual(redact_pii("Bearer abc123"), "Bearer [REDACTED]")


if __name__ == "__main__":
    unittest.main()
