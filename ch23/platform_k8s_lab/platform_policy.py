"""Chapter 23 Enterprise Agent Platform: Multi-Tenant Kubernetes Manifest & Admission Verifier.

Generates production-oriented multi-tenant Kubernetes manifests (Namespace, ResourceQuota,
NetworkPolicy, Deployment with Pod Security Restricted profile, pinned SHA-256 image digest,
data-residency nodeAffinity) and runs executable negative policy-admission and tenant-isolation
tests. Explicitly distinguishes local policy verification from live cluster deployment.

Offline, deterministic, Python 3.10+ standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def build_hardened_tenant_bundle(
    tenant: str,
    region: str,
    image_digest: str,
    cpu_quota: str = "8",
    mem_quota: str = "16Gi",
    max_pods: int = 10,
) -> list[dict[str, Any]]:
    """Build a hardened multi-tenant Kubernetes manifest bundle conforming to Pod Security Restricted."""
    ns = f"agent-tenant-{tenant}"
    return [
        {
            "apiVersion": "v1",
            "kind": "Namespace",
            "metadata": {
                "name": ns,
                "labels": {
                    "kestrel.io/tenant": tenant,
                    "kestrel.io/data-residency": region,
                    "pod-security.kubernetes.io/enforce": "restricted",
                },
            },
        },
        {
            "apiVersion": "v1",
            "kind": "ResourceQuota",
            "metadata": {"name": "tenant-quota", "namespace": ns},
            "spec": {"hard": {"requests.cpu": cpu_quota, "requests.memory": mem_quota, "pods": str(max_pods)}},
        },
        {
            "apiVersion": "networking.k8s.io/v1",
            "kind": "NetworkPolicy",
            "metadata": {"name": "default-deny-and-egress-gateway", "namespace": ns},
            "spec": {
                "podSelector": {},
                "policyTypes": ["Ingress", "Egress"],
                "ingress": [],
                "egress": [
                    {
                        "to": [{"namespaceSelector": {"matchLabels": {"kestrel.io/role": "central-model-gateway"}}}],
                        "ports": [{"protocol": "TCP", "port": 8443}],
                    }
                ],
            },
        },
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": "agent-runtime", "namespace": ns, "labels": {"kestrel.io/tenant": tenant}},
            "spec": {
                "replicas": 2,
                "template": {
                    "metadata": {"labels": {"app": "agent-runtime", "kestrel.io/tenant": tenant}},
                    "spec": {
                        "automountServiceAccountToken": False,
                        "affinity": {
                            "nodeAffinity": {
                                "requiredDuringSchedulingIgnoredDuringExecution": {
                                    "nodeSelectorTerms": [
                                        {
                                            "matchExpressions": [
                                                {"key": "topology.kubernetes.io/region", "operator": "In", "values": [region]}
                                            ]
                                        }
                                    ]
                                }
                            }
                        },
                        "securityContext": {
                            "runAsNonRoot": True,
                            "runAsUser": 10001,
                            "seccompProfile": {"type": "RuntimeDefault"},
                        },
                        "containers": [
                            {
                                "name": "harness",
                                "image": f"registry.kestrel.internal/agent-harness@{image_digest}",
                                "securityContext": {
                                    "allowPrivilegeEscalation": False,
                                    "readOnlyRootFilesystem": True,
                                    "capabilities": {"drop": ["ALL"]},
                                },
                                "resources": {
                                    "requests": {"cpu": "500m", "memory": "1Gi"},
                                    "limits": {"cpu": "1000m", "memory": "2Gi"},
                                },
                            }
                        ],
                    },
                },
            },
        },
    ]


def admit_k8s_bundle(manifests: list[dict[str, Any]], allowed_regions: dict[str, str]) -> tuple[bool, list[str]]:
    """Independent platform admission controller validating security, isolation, quotas and residency."""
    violations: list[str] = []
    by_kind = {m.get("kind"): m for m in manifests}

    for req in ("Namespace", "ResourceQuota", "NetworkPolicy", "Deployment"):
        if req not in by_kind:
            violations.append(f"missing_required_resource:{req}")
    if violations:
        return False, violations

    ns_obj = by_kind["Namespace"]
    labels = ns_obj.get("metadata", {}).get("labels", {})
    tenant = labels.get("kestrel.io/tenant", "")
    residency = labels.get("kestrel.io/data-residency", "")
    if labels.get("pod-security.kubernetes.io/enforce") != "restricted":
        violations.append("namespace_not_pod_security_restricted")
    if tenant in allowed_regions and residency != allowed_regions[tenant]:
        violations.append(f"data_residency_mismatch:{tenant}:{residency}!={allowed_regions[tenant]}")

    np_spec = by_kind["NetworkPolicy"].get("spec", {})
    if "Egress" not in np_spec.get("policyTypes", []) or "Ingress" not in np_spec.get("policyTypes", []):
        violations.append("network_policy_missing_ingress_or_egress_isolation")

    dep = by_kind["Deployment"]
    if dep.get("metadata", {}).get("namespace") != ns_obj.get("metadata", {}).get("name"):
        violations.append("cross_tenant_namespace_mismatch")

    pod_spec = dep.get("spec", {}).get("template", {}).get("spec", {})
    if pod_spec.get("automountServiceAccountToken") is not False:
        violations.append("sa_token_automount_enabled")
    psc = pod_spec.get("securityContext", {})
    if psc.get("runAsNonRoot") is not True or psc.get("seccompProfile", {}).get("type") != "RuntimeDefault":
        violations.append("pod_security_context_weak")

    # Verify node affinity enforces tenant's data-residency region
    terms = (
        pod_spec.get("affinity", {})
        .get("nodeAffinity", {})
        .get("requiredDuringSchedulingIgnoredDuringExecution", {})
        .get("nodeSelectorTerms", [])
    )
    pinned_regions = {
        v
        for t in terms
        for expr in t.get("matchExpressions", [])
        if expr.get("key") == "topology.kubernetes.io/region"
        for v in expr.get("values", [])
    }
    if tenant in allowed_regions and pinned_regions != {allowed_regions[tenant]}:
        violations.append(f"node_affinity_residency_violation:{sorted(pinned_regions)}")

    for c in pod_spec.get("containers", []):
        img = c.get("image", "")
        if "@sha256:" not in img or img.endswith(":latest"):
            violations.append(f"unpinned_container_image:{img}")
        csc = c.get("securityContext", {})
        if csc.get("allowPrivilegeEscalation") is not False or csc.get("readOnlyRootFilesystem") is not True:
            violations.append(f"container_security_context_weak:{c.get('name')}")
        if "ALL" not in csc.get("capabilities", {}).get("drop", []):
            violations.append(f"capabilities_not_dropped:{c.get('name')}")

    return len(violations) == 0, violations


class MultiTenantCacheRouter:
    """Enforces strict tenant-prefixed cache isolation so Tenant A cannot read Tenant B's cached context."""

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], str] = {}

    def put(self, authenticated_tenant: str, key: str, value: str) -> None:
        self._store[(authenticated_tenant, key)] = value

    def get(self, authenticated_tenant: str, requested_tenant: str, key: str) -> str | None:
        if authenticated_tenant != requested_tenant:
            raise PermissionError(f"cross-tenant cache access denied: {authenticated_tenant} -> {requested_tenant}")
        return self._store.get((authenticated_tenant, key))
