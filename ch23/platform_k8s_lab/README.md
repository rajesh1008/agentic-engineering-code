# Chapter 23 Multi-Tenant Enterprise Agent Platform Lab (`ch23/platform_k8s_lab`)

Generates hardened multi-tenant Kubernetes manifests (Namespace with Pod Security Restricted, ResourceQuota, default-deny egress-gateway NetworkPolicy, non-root digest-pinned Deployment with data-residency nodeAffinity) and runs 5 negative policy-admission and tenant-isolation tests.

```bash
python3 -m unittest -v test_platform_k8s
```

**Honesty disclosure:** Manifests are verified locally by the executable admission policy verifier; no live `kind`/`k3d`/`minikube` Kubernetes cluster was deployed on this host.
