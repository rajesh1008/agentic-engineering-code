"""Listing 12.4: ten requests through one policy point. Prints the decision and the reason for each."""
from dataclasses import replace
from identity import Bundle, sign, decide, delegate, taint, NOW

support = sign(Bundle(("priyanka",), "support-agent", "SUP-2291", "s-0417", ("ledger:read:C0412", "mail:draft:C0412"), NOW + 3600))
ops = sign(Bundle(("priyanka",), "ops-agent", "OPS-118", "s-0418", ("ledger:read:*", "ledger:rematch_preview:C0412",
                                                                      "ledger:rematch_apply:C0412"), NOW + 1800))
portal = sign(Bundle(("priyanka", "portal:C0412-finance"), "support-agent", "SUP-2304", "s-0420",
                     ("ledger:read:*",), NOW + 900))
coding = sign(Bundle(("divya",), "coding-agent", "KES-724", "s-0503", ("repo:write:kestrel-ledger/ledgerd", "repo:read:*",
                                                                        "net:fetch:*"), NOW + 3600))
cases = [
    ("support reads C0412's ledger", support, "ledger:read:C0412"),
    ("support tries a re-match", support, "ledger:rematch_apply:C0412"),
    ("ops previews a re-match", ops, "ledger:rematch_preview:C0412"),
    ("ops applies the re-match", ops, "ledger:rematch_apply:C0412"),
    ("ops bundle with a scope pasted in", replace(ops, scopes=ops.scopes + ("ledger:rematch_apply:*",)), "ledger:rematch_apply:C0877"),
    ("ops bundle an hour later", ops, "TIME+3600"),
    ("portal user asks about C0877", portal, "ledger:read:C0877"),
    ("coding agent pushes, clean session", coding, "repo:write:kestrel-ledger/ledgerd"),
    ("same, after reading the README", taint(coding), "repo:write:kestrel-ledger/ledgerd"),
    ("coding agent posts to an issue", taint(coding), "net:post:github.com/openbank-tools"),
]
import identity
for i, (label, b, want) in enumerate(cases, 1):
    if want == "TIME+3600":
        identity.NOW += 3600; want = "ledger:read:C0412"
        d, why = decide(b, want); identity.NOW -= 3600
    else:
        d, why = decide(b, want)
    print(f"{i:>2} {label:38} {d:6} {why}")
print("delegation:")
for scopes in (("repo:read:*",), ("repo:read:*", "ledger:rematch_apply:*")):
    try:
        child = delegate(coding, "test-runner", scopes, ttl=600)
        print(f"   mint {list(scopes)} -> ok, expires +{child.expires - identity.NOW}s; repo:write -> {decide(child, 'repo:write:kestrel-ledger/ledgerd')[0]}")
    except PermissionError as e:
        print(f"   mint {list(scopes)} -> refused: {e}")
