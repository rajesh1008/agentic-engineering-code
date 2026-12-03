"""Listing 18.5: the onboarding as a long-lived entity. Events arrive from outside and out of order; every
transition names its trigger, its guard and its effect, and every event, accepted or refused, leaves an audit row.
The machine does not run the onboarding: its effects START runs (the orchestrator of Listings 18.3-18.4)."""

# (trigger, from_state) -> (guard, guard_text, to_state, effect)
T = {
  ("samples_received", "requested"):  (lambda e, s: e["n"] >= 3, "3+ statements", "onboarding", "start onboarding run"),
  ("run_done", "onboarding"):         (lambda e, s: True, "", "live", "release held statements"),
  ("cancel_requested", "onboarding"): (lambda e, s: not s["pivot_passed"], "pivot not passed", "cancelling", "start compensation"),
  ("saga_compensated", "cancelling"): (lambda e, s: True, "", "cancelled", "close ticket; tell Sam"),
  ("saga_stuck", "cancelling"):       (lambda e, s: True, "", "needs_person", "dead letter to Rahul"),
  ("offboard_requested", "live"):     (lambda e, s: True, "", "offboarding", "start offboarding run (CSV on, feed off)"),
  ("offboard_done", "offboarding"):   (lambda e, s: True, "", "offboarded", "archive"),
}
DEFERRED = {"statement_arrived": {"onboarding": "hold until live", "live": "post via feed",
                                  "cancelling": "ignore (CSV still on)", "cancelled": "ignore (CSV still on)"}}

class Onboarding:
    def __init__(self, cid): self.cid, self.state, self.held, self.pivot_passed = cid, "requested", 0, False

    def handle(self, seq, event, **e):
        frm = self.state
        if event == "pivot_passed":                                   # a fact from the run, not a transition
            self.pivot_passed = True; return f"{seq:>2} {self.cid} {event:18} {frm:>12}             fact recorded"
        if event in DEFERRED:
            action = DEFERRED[event].get(frm, "refused: no rule for this state")
            if action == "hold until live": self.held += 1
            return f"{seq:>2} {self.cid} {event:18} {frm:>12}             {action}"
        rule = T.get((event, frm))
        if not rule:
            return f"{seq:>2} {self.cid} {event:18} {frm:>12}             REFUSED: no transition from {frm}"
        guard, gtext, to, effect = rule
        if not guard(e, self.__dict__):
            why = "past the pivot: cancelling is now an offboarding" if event == "cancel_requested" else f"guard failed ({gtext})"
            return f"{seq:>2} {self.cid} {event:18} {frm:>12}             REFUSED: {why}"
        self.state = to
        if to == "live" and self.held: effect += f" ({self.held} posted)"; self.held = 0
        return f"{seq:>2} {self.cid} {event:18} {frm:>12} -> {to:<10} {effect}"

M = {c: Onboarding(c) for c in ("C1042", "C1063", "C1071")}
EVENTS = [("C1042", "samples_received", {"n": 3}), ("C1063", "samples_received", {"n": 2}),
          ("C1071", "samples_received", {"n": 4}), ("C1042", "statement_arrived", {}),
          ("C1063", "samples_received", {"n": 3}), ("C1042", "pivot_passed", {}), ("C1063", "cancel_requested", {}),
          ("C1042", "statement_arrived", {}), ("C1071", "pivot_passed", {}), ("C1063", "statement_arrived", {}),
          ("C1042", "run_done", {}), ("C1071", "cancel_requested", {}), ("C1063", "saga_compensated", {}),
          ("C1063", "run_done", {}), ("C1042", "statement_arrived", {}), ("C1071", "run_done", {}),
          ("C1071", "offboard_requested", {}), ("C1071", "offboard_done", {})]
print(f"{'#':>2} {'cust':5} {'event':18} {'from':>12}    {'to':<10} effect")
for i, (c, ev, e) in enumerate(EVENTS, 1): print(M[c].handle(i, ev, **e))
print("final: " + ", ".join(f"{c} {m.state}" for c, m in M.items()))
