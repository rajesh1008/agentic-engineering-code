"""Listing 19.3: the autonomy ladder as one pure function, approval chains with distinct signers and a floor,
the brake, and gate timeouts that read as denial. After Johnson, Harness Engineering, Ch 58 ("The autonomy
ladder") and Ch 57 ("What the dark cannot do"). Run: python3 oversight.py"""
from factory import approval_required, chain_satisfied, gate_wait, LEVEL_NAMES

STEPS = ["contract_approval", "build", "verify", "merge_new_files", "merge_shared", "deploy_shadow", "switch"]
PROCESSES = {   # level, gated steps (Kestrel, 23 October 2028)
    "kbg-money-path": ("L1", {"every_transition"}),
    "importer-line":  ("L2", {"contract_approval", "merge_shared", "switch"}),
    "deps-loop":      ("L2", {"contract_approval", "merge_shared"}),
    "docs-loop":      ("L4", set()),
}


def table(brake=False):
    print(f"{'process':<16}{'level':<14}" + "".join(f"{s[:13]:<14}" for s in STEPS))
    for name, (lvl, gated) in PROCESSES.items():
        cells = ["WAIT" if approval_required(lvl, s, gated, brake) else "-" for s in STEPS]
        print(f"{name:<16}{lvl + ' ' + LEVEL_NAMES[lvl]:<14}" + "".join(f"{c:<14}" for c in cells))


if __name__ == "__main__":
    print("== who waits for a person (WAIT) at each step, normal running")
    table()
    print("\n== the brake pulled (factory:manual)")
    table(brake=True)
    print("\n== approval chain for importer-line merge_shared: [developer, platform], floor platform")
    chain, floor = ["developer", "platform"], "platform"
    cases = [("Divya then Anjali", [("divya", "developer"), ("anjali", "platform")]),
             ("Anjali twice", [("anjali", "platform"), ("anjali", "platform")]),
             ("Divya then Sam", [("divya", "developer"), ("sam", "developer")]),
             ("Divya only", [("divya", "developer")]),
             ("Tom then Rahul", [("tom", "platform"), ("rahul", "platform")])]
    for label, sigs in cases:
        ok, why = chain_satisfied(chain, sigs, floor)
        print(f"  {label:<20} {'MERGE' if ok else 'REFUSED':<8} {why}")
    print("\n== an unsigned gate at night (SLA 4 working hours)")
    for label, after in (("signed at 09:40 (1.2 h into the day)", 1.2), ("signed at 14:30 (5.5 h)", 5.5), ("never signed", None)):
        print(f"  {label:<38} {gate_wait(after, 4)}")
