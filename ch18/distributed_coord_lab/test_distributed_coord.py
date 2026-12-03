"""Automated fault-injection test suite for Chapter 18 Distributed Coordination Laboratory.

Exercises two live local loopback HTTP servers backed by separate SQLite databases.
Run: python3 -m unittest -v test_distributed_coord
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from coordinator_and_receiver import (
    CoordinatorStore,
    ReceiverStore,
    http_json,
    quorum_valid,
    raft_fault_tolerance,
    start_coordinator_server,
    start_receiver_server,
)


class TestDistributedCoordLab(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        base = Path(self._tmp.name)
        self.coord_store = CoordinatorStore(base / "coord.db", budget_units=5, max_active_leases=2)
        self.recv_store = ReceiverStore(base / "receiver.db")
        self.coord_srv, self.coord_url = start_coordinator_server(self.coord_store)
        self.recv_srv, self.recv_url = start_receiver_server(self.recv_store)

    def tearDown(self) -> None:
        self.coord_srv.shutdown()
        self.coord_srv.server_close()
        self.recv_srv.shutdown()
        self.recv_srv.server_close()
        self._tmp.cleanup()

    def test_01_stale_worker_after_gc_pause_blocked_by_fencing_token(self):
        # Worker A acquires lease (token=1) at t=0 with 10s TTL.
        c1, r1 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "MIG-1", "owner": "worker-A", "ttl_s": 10.0, "now_s": 0.0})
        self.assertEqual((c1, r1["fencing_token"]), (200, 1))

        # Worker A suffers a 20s GC pause; at t=20s lease has expired, so Worker B acquires token=2 and commits!
        c2, r2 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "MIG-1", "owner": "worker-B", "ttl_s": 10.0, "now_s": 20.0})
        self.assertEqual((c2, r2["fencing_token"]), (200, 2))
        ec_b, er_b = http_json("POST", f"{self.recv_url}/effects", {"resource_id": "MIG-1", "idem_key": "k-b", "fencing_token": 2, "expected_version": 0, "value": "worker-B-commit"})
        self.assertEqual((ec_b, er_b["version"]), (200, 1))

        # Stale Worker A wakes up and attempts to write with old token=1 -> Receiver rejects 409 stale_fencing_token!
        ec_a, er_a = http_json("POST", f"{self.recv_url}/effects", {"resource_id": "MIG-1", "idem_key": "k-a", "fencing_token": 1, "expected_version": 1, "value": "stale-overwrite"})
        self.assertEqual(ec_a, 409)
        self.assertEqual(er_a["error"], "stale_fencing_token")

        # Authoritative receiver readback confirms Worker B's commit survived untouched.
        gc, gr = http_json("GET", f"{self.recv_url}/effects/MIG-1")
        self.assertEqual((gc, gr["value"], gr["highest_token"]), (200, "worker-B-commit", 2))

    def test_02_optimistic_concurrency_version_conflict_rejected(self):
        _, r1 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "MIG-2", "owner": "w1", "ttl_s": 30.0, "now_s": 0.0})
        tok = r1["fencing_token"]
        c_ok, _ = http_json("POST", f"{self.recv_url}/effects", {"resource_id": "MIG-2", "idem_key": "k1", "fencing_token": tok, "expected_version": 0, "value": "v1"})
        self.assertEqual(c_ok, 200)
        # Writing again with stale expected_version=0 is rejected with 409 optimistic_concurrency_conflict
        c_bad, r_bad = http_json("POST", f"{self.recv_url}/effects", {"resource_id": "MIG-2", "idem_key": "k2", "fencing_token": tok, "expected_version": 0, "value": "v2"})
        self.assertEqual((c_bad, r_bad["error"]), (409, "optimistic_concurrency_conflict"))

    def test_03_duplicate_delivery_deduplicated_and_payload_conflict_rejected(self):
        _, r1 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "MIG-3", "owner": "w1", "ttl_s": 30.0, "now_s": 0.0})
        tok = r1["fencing_token"]
        payload = {"resource_id": "MIG-3", "idem_key": "idem-dup", "fencing_token": tok, "expected_version": 0, "value": "exact"}
        c1, d1 = http_json("POST", f"{self.recv_url}/effects", payload)
        c2, d2 = http_json("POST", f"{self.recv_url}/effects", payload)
        self.assertEqual((c1, d1["deduplicated"]), (200, False))
        self.assertEqual((c2, d2["deduplicated"]), (200, True))
        self.assertEqual(self.recv_store.effect_count(), 1)
        # Same key with altered payload is rejected!
        c3, d3 = http_json("POST", f"{self.recv_url}/effects", {**payload, "value": "mutated"})
        self.assertEqual((c3, d3["error"]), (409, "idempotency_payload_conflict"))

    def test_04_partition_dropped_response_reconciled_by_authoritative_readback(self):
        _, r1 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "MIG-4", "owner": "w1", "ttl_s": 30.0, "now_s": 0.0})
        tok = r1["fencing_token"]
        self.recv_store.inject_drop_response_after_commit = True
        c_timeout, _ = http_json("POST", f"{self.recv_url}/effects", {"resource_id": "MIG-4", "idem_key": "k-part", "fencing_token": tok, "expected_version": 0, "value": "committed-before-504"})
        self.assertEqual(c_timeout, 504)
        # Independent authoritative readback proves commit succeeded -> no duplicate posting needed!
        gc, gr = http_json("GET", f"{self.recv_url}/effects/MIG-4")
        self.assertEqual((gc, gr["value"], gr["version"]), (200, "committed-before-504", 1))
        self.assertEqual(self.recv_store.effect_count(), 1)

    def test_05_admission_backpressure_and_distributed_budget_exhaustion(self):
        # max_active_leases = 2 -> 3rd concurrent lease rejected with HTTP 429 admission_backpressure
        c1, _ = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "R1", "owner": "w1", "ttl_s": 30.0, "cost_units": 2, "now_s": 0.0})
        c2, _ = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "R2", "owner": "w2", "ttl_s": 30.0, "cost_units": 2, "now_s": 0.0})
        c3, r3 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "R3", "owner": "w3", "ttl_s": 30.0, "cost_units": 1, "now_s": 0.0})
        self.assertEqual((c1, c2, c3, r3["error"]), (200, 200, 429, "admission_backpressure"))

        # After R1/R2 expire at t=40s, only 1 budget unit remains -> requesting 2 units returns 429 distributed_budget_exhausted
        c4, r4 = http_json("POST", f"{self.coord_url}/lease/acquire", {"resource_id": "R3", "owner": "w3", "ttl_s": 30.0, "cost_units": 2, "now_s": 40.0})
        self.assertEqual((c4, r4["error"]), (429, "distributed_budget_exhausted"))

    def test_06_quorum_intersection_and_raft_fault_tolerance_maths(self):
        self.assertTrue(quorum_valid(3, 2, 2))
        self.assertTrue(quorum_valid(5, 3, 3))
        self.assertFalse(quorum_valid(5, 2, 3))  # R+W = 5 not > 5
        self.assertFalse(quorum_valid(4, 3, 2))  # W=2 not > 2 (split-brain writes possible)
        self.assertEqual(raft_fault_tolerance(3), 1)
        self.assertEqual(raft_fault_tolerance(5), 2)


if __name__ == "__main__":
    unittest.main()
