"""Lab: an enterprise skill registry with versions, signatures, policy, test evidence and
compatibility metadata. Run: python3 skillreg.py"""
import ed25519, stats
from fixtures import trust_store, SUBMISSIONS, HOSTS
from registry import Registry

RFC8032_T1 = ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
              "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
              "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065"
              "224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")


def main():
    sk, pk, sig = (bytes.fromhex(x) for x in RFC8032_T1)
    ok = ed25519.public_key(sk) == pk and ed25519.sign(sk, b"") == sig and ed25519.verify(pk, b"", sig)
    print("1. Ed25519 self-test against RFC 8032 test vector 1:", "PASS" if ok else "FAIL")

    t = trust_store()
    print("\n2. Trust store (publisher, tier, threshold, namespaces, keys)")
    for p in t.publishers.values():
        ks = ", ".join(f"{k[:8]}{' REVOKED' if t.keys[k].revoked else ''}{' exp ' + t.keys[k].not_after if t.keys[k].not_after < '2026-12-10' else ''}" for k in p.keyids)
        print(f"   {p.pid:<17} {p.tier:<12} {p.threshold}-of-{len(p.keyids)}  {','.join(p.namespaces):<34} {ks}")

    r = Registry(t)
    print("\n3. Admission decisions (policy", r.policy["policy_version"] + ")")
    for env, bundle in SUBMISSIONS:
        print("  ", r.publish(env, bundle).line())
    counts = {}
    for d in r.log:
        counts[d.status] = counts.get(d.status, 0) + 1
    print("   totals:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))

    print("\n4. Lifecycle")
    r.transition("lint-docs", "0.1.0", "approved", "sec-review:priyanka", "manual review of a read-only community skill")
    print("   lint-docs@0.1.0 quarantined -> approved by sec-review:priyanka")
    try:
        r.transition("write-migration", "2.1.0", "approved", "ledger-team", "looks fine")
    except ValueError as e:
        print("   refused:", e)
    r.transition("run-fast-tests", "1.0.0", "deprecated", "kestrel-platform", "superseded by 2.0.0 on harness 3")
    print("   run-fast-tests@1.0.0 approved -> deprecated (still resolvable, with a warning)")
    try:
        r.transition("ledger-hotfix", "1.0.0", "approved", "x", "y")
    except KeyError:
        print("   ledger-hotfix@1.0.0 was never admitted, so there is nothing to approve")

    print("\n5. Discovery for a task needing {db-migration, test-runner:fast} on host ledgerd-ci (harness 2.6.0)")
    hits, excl = r.discover({"db-migration", "test-runner:fast"}, HOSTS["ledgerd-ci"])
    for cov, n, v, st in hits:
        print(f"   coverage {cov:.2f}  {n}@{v} ({st})")
    for n, v, why in excl:
        print(f"   excluded {n}@{v}: {'; '.join(why)}")

    print("\n6. Resolution")
    cases = [("A", "ledgerd-ci", {"write-migration": "^2.0.0"}),
             ("B", "next-harness", {"run-fast-tests": ">=1.0.0", "write-migration": "^2.0.0"}),
             ("C", "next-harness", {"run-fast-tests": "^2.0.0", "write-migration": "^2.0.0"})]
    locks = {}
    for tag, host, roots in cases:
        lock, trace, explored = r.resolve(roots, HOSTS[host])
        print(f"   {tag}. host {host}, roots {roots}: candidates examined {explored}")
        for line in trace:
            print("      " + line)
        if lock:
            locks[tag] = lock
            print("      lock: " + "; ".join(f"{n}@{p['version']} ({p['state']}, {p['digest'][7:19]})" for n, p in lock.items()))
        else:
            print("      CONFLICT: no lockfile")
    r.transition("write-migration", "2.0.0", "revoked", "sec-review:priyanka", "unsafe backfill on large tables")
    print("   write-migration@2.0.0 revoked; re-verifying lock A at session start:")
    for prob in r.verify_lock(locks["A"]):
        print("      " + prob)
    lock, trace, _ = r.resolve({"write-migration": "^2.0.0"}, HOSTS["ledgerd-ci"])
    print("   re-resolve A:", "CONFLICT (" + trace[-1] + ")" if lock is None else lock)

    print("\n7. Evidence arithmetic")
    for p0, dl in ((0.90, 0.10), (0.90, 0.05), (0.90, 0.02)):
        print(f"   golden tasks per version to detect a drop {p0:.2f} -> {p0 - dl:.2f} (alpha 0.05, power 0.8): {stats.n_per_arm(p0, dl)}")
    lo, hi = stats.wilson(46, 50)
    print(f"   write-migration 2.0.0 passed 46/50: 95% Wilson interval [{lo:.3f}, {hi:.3f}]")
    print(f"   2.1.0 vs 2.0.0 (41/50 vs 46/50): z = {stats.regression_z(41, 50, 46, 50)[0]:.2f}, one-sided p = {stats.regression_z(41, 50, 46, 50)[1]:.3f}; "
          f"Newcombe lower bound {stats.newcombe_lower(41, 50, 46, 50):+.3f}")
    print(f"   1.3.0 vs 1.2.0 (412/500 vs 455/500): z = {stats.regression_z(412, 500, 455, 500)[0]:.2f}, one-sided p = {stats.regression_z(412, 500, 455, 500)[1]:.6f}")
    for k, n in ((1, 1), (1, 3), (2, 3), (3, 5)):
        print(f"   P(at least {k} of {n} keys compromised | q = 0.02 each, independent) = {stats.p_threshold_compromise(k, n, 0.02):.6f}")
    for refresh in (1, 7, 30):
        e, w = stats.exposure_days(2, refresh)
        print(f"   revocation exposure, detect 2 d, client refresh every {refresh:>2} d: expected {e:.1f} d, worst {w:.1f} d")


if __name__ == "__main__":
    main()
