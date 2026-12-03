"""Automated negative policy-admission and tenant-isolation tests for Chapter 23 Platform Lab.

Run: python3 -m unittest -v test_platform_k8s
"""
from __future__ import annotations

import copy
import unittest

from platform_policy import MultiTenantCacheRouter, admit_k8s_bundle, build_hardened_tenant_bundle


class TestPlatformK8sLab(unittest.TestCase):
    def setUp(self) -> None:
        self.allowed = {"kestrel-uk": "eu-west-2", "kestrel-eu": "eu-central-1"}
        self.digest = "sha256:" + "a" * 64
        self.valid_bundle = build_hardened_tenant_bundle("kestrel-uk", "eu-west-2", self.digest)

    def test_01_hardened_multi_tenant_bundle_passes_admission(self):
        ok, v = admit_k8s_bundle(self.valid_bundle, self.allowed)
        self.assertTrue(ok, v)

    def test_02_unpinned_latest_image_and_privileged_container_rejected(self):
        bad = copy.deepcopy(self.valid_bundle)
        c = bad[3]["spec"]["template"]["spec"]["containers"][0]
        c["image"] = "registry.kestrel.internal/agent-harness:latest"
        c["securityContext"]["allowPrivilegeEscalation"] = True
        ok, v = admit_k8s_bundle(bad, self.allowed)
        self.assertFalse(ok)
        self.assertTrue(any("unpinned_container_image" in x for x in v))
        self.assertTrue(any("container_security_context_weak" in x for x in v))

    def test_03_missing_network_policy_or_quota_rejected(self):
        no_np = [m for m in self.valid_bundle if m["kind"] != "NetworkPolicy"]
        ok, v = admit_k8s_bundle(no_np, self.allowed)
        self.assertFalse(ok)
        self.assertIn("missing_required_resource:NetworkPolicy", v)

    def test_04_data_residency_violation_eu_tenant_on_us_node_rejected(self):
        bad = build_hardened_tenant_bundle("kestrel-eu", "us-east-1", self.digest)
        ok, v = admit_k8s_bundle(bad, self.allowed)
        self.assertFalse(ok)
        self.assertTrue(any("data_residency_mismatch" in x for x in v))
        self.assertTrue(any("node_affinity_residency_violation" in x for x in v))

    def test_05_cross_tenant_cache_leakage_blocked(self):
        cache = MultiTenantCacheRouter()
        cache.put("kestrel-uk", "prompt:invoice-42", "uk-secret-context")
        self.assertEqual(cache.get("kestrel-uk", "kestrel-uk", "prompt:invoice-42"), "uk-secret-context")
        with self.assertRaises(PermissionError):
            cache.get("kestrel-eu", "kestrel-uk", "prompt:invoice-42")


if __name__ == "__main__":
    unittest.main()
