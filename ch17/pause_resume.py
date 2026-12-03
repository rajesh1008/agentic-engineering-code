"""Listing 17.7: a run that waits over a bank-holiday weekend, resumed two ways (KES-1233, illustrative).

kbg proposes a customer-visible effect: switch C0689's scheduled monthly export from kreports to the new ReportSpec
renderer. The effect needs an approval, so the run suspends (Koenigstein, 2026, Ch 2: approval and execution are
separate transitions; the approval refers to one concrete proposed effect). While it waits, the world moves.
  naive resume:       loads the checkpoint, sees 'approved', executes the stored arguments
  revalidating resume: authenticates, rebuilds state from events, re-reads the outside world, compares the effect
                       it would run now with the effect that was approved, and asks again if they differ
                       (LangGraph's interrupt guidance: after a long pause, re-read external state before the
                       mutating side effect). Run: python3 pause_resume.py"""
import hashlib, json

def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:8]

# The outside world, as functions of time (all fictional). Times are UK local, 2028.
WORLD = {
    "main_head":  [("Fri 26 May 17:31", "a41c9e2"), ("Fri 26 May 18:20", "d07f3b8")],   # KES-1236 merged by Tom
    "recipients": [("Fri 26 May 17:31", ["ap@fenwickhollis.example", "j.okoro@fenwickhollis.example"]),
                   ("Sat 27 May 10:12", ["ap@fenwickhollis.example"])],                    # customer removed a leaver
    "render_diff": {"a41c9e2": 0, "d07f3b8": 3},   # statements whose output differs from the approved sample
}
ORDER = ["Fri 26 May 17:31", "Fri 26 May 17:40", "Fri 26 May 18:20", "Fri 26 May 18:31", "Sat 27 May 10:12",
         "Tue 30 May 09:05", "Tue 30 May 09:06"]

def at(key, when):
    val = None
    for t, v in WORLD[key]:
        if ORDER.index(t) <= ORDER.index(when): val = v
    return val

def proposal(when):
    head = at("main_head", when)
    return {"customer": "C0689", "renderer": "reportspec", "built_on": head,
            "recipients": at("recipients", when), "sample_diffs": WORLD["render_diff"][head]}

TOKEN = {"issued": "Fri 26 May 17:31", "expires": "Fri 26 May 18:31", "scope": "kbg:exports:write"}
EVENTS = []
def log(when, what, **kw): EVENTS.append({"at": when, "event": what, **kw}); print(f"  {when}  {what:<22} {json.dumps(kw)}")

def suspend():
    p = proposal("Fri 26 May 17:40")
    log("Fri 26 May 17:40", "approval_requested", action="switch_export", effect=h(p), approver="priyanka")
    return {"node": "switch_export", "status": "waiting_for_approval", "args": p, "effect": h(p)}

def approve(cp):
    log("Tue 30 May 09:05", "approved", by="priyanka", effect=cp["effect"])
    return {"by": "priyanka", "effect": cp["effect"], "at": "Tue 30 May 09:05"}

def token_valid(now):
    return ORDER.index(now) < ORDER.index(TOKEN["expires"])

def naive(cp, appr, now):
    print("\nnaive resume")
    if not token_valid(now):
        log(now, "token_refreshed", scope=TOKEN["scope"])
    log(now, "EFFECT switch_export", args_effect=cp["effect"], recipients=len(cp["args"]["recipients"]),
        built_on=cp["args"]["built_on"])
    return "switched, on an approval for an export that no longer exists"

def revalidating(cp, appr, now, principal="kbg-worker", tenant="kestrel"):
    print("\nrevalidating resume")
    checks = []
    checks.append(("caller owns the run", principal == "kbg-worker" and tenant == "kestrel"))
    rebuilt = [e for e in EVENTS if e["event"] in ("approval_requested", "approved")]
    checks.append(("events rebuild the checkpoint", rebuilt[0]["effect"] == cp["effect"]))
    checks.append(("approval names this effect", appr["effect"] == cp["effect"]))
    fresh = proposal(now)
    for field in ("built_on", "recipients", "sample_diffs"):
        checks.append((f"{field} unchanged since request", fresh[field] == cp["args"][field]))
    checks.append(("credential still valid", token_valid(now)))
    for name, ok in checks:
        print(f"    {'ok  ' if ok else 'FAIL'} {name}")
    if not token_valid(now):
        log(now, "token_minted", scope=TOKEN["scope"], ttl="15m", note="fresh, never reused")
    if h(fresh) != cp["effect"]:
        log(now, "approval_requested", action="switch_export", effect=h(fresh), approver="priyanka",
            reason=f"main moved {cp['args']['built_on']}->{fresh['built_on']}; {fresh['sample_diffs']} sample diffs; "
                   f"recipients {len(cp['args']['recipients'])}->{len(fresh['recipients'])}")
        return "re-asked: the approved effect and the effect it would run now differ"
    log(now, "EFFECT switch_export", key=f"KES-1233:C0689:switch_export:{cp['effect']}")
    return "switched"

if __name__ == "__main__":
    print("run KES-1233, item C0689 (all times UK local, fictional)")
    cp = suspend()
    log("Fri 26 May 18:20", "world: main moved", head="d07f3b8", by="KES-1236")
    log("Fri 26 May 18:31", "world: token expired", scope=TOKEN["scope"])
    log("Sat 27 May 10:12", "world: recipients", count=1)
    appr = approve(cp)
    now = "Tue 30 May 09:06"
    events_before = len(EVENTS)
    print("  => " + naive(cp, appr, now))
    del EVENTS[events_before:]
    print("  => " + revalidating(cp, appr, now))
    print(f"\npaused 3 d 15 h 26 min; 3 outside changes and 1 expiry; approved effect {cp['effect']}, "
          f"effect it would run now {h(proposal(now))}")
