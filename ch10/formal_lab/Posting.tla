------------------------------ MODULE Posting ------------------------------
EXTENDS Naturals, Integers, FiniteSets
CONSTANT Capacity
Ops == {0, 1}
VARIABLES epoch, phase, approval, effects, stale
vars == <<epoch, phase, approval, effects, stale>>
Active == {"reserved", "sent", "unknown", "verified"}
Used == Cardinality({i \in Ops: phase[i] \in Active})
Init == /\ epoch = 0
        /\ phase = [i \in Ops |-> "new"]
        /\ approval = [i \in Ops |-> -1]
        /\ effects = [i \in Ops |-> 0]
        /\ stale = [i \in Ops |-> FALSE]
Revoke == /\ epoch = 0 /\ epoch' = 1
          /\ UNCHANGED <<phase, approval, effects, stale>>
Approve(i) == /\ phase[i] = "new"
              /\ phase' = [phase EXCEPT ![i] = "approved"]
              /\ approval' = [approval EXCEPT ![i] = epoch]
              /\ UNCHANGED <<epoch, effects, stale>>
Move(i, from, to) == /\ phase[i] \in from
                     /\ phase' = [phase EXCEPT ![i] = to]
                     /\ UNCHANGED <<epoch, approval, effects, stale>>
Reserve(i) == /\ approval[i] = epoch /\ Used < Capacity
              /\ Move(i, {"approved"}, "reserved")
Dispatch(i) == /\ approval[i] = epoch
               /\ Move(i, {"reserved"}, "sent")
Commit(i) == /\ phase[i] \in {"sent", "unknown"}
             /\ approval[i] = epoch /\ effects[i] = 0
             /\ effects' = [effects EXCEPT ![i] = 1]
             /\ stale' = [stale EXCEPT ![i] = (approval[i] # epoch)]
             /\ UNCHANGED <<epoch, phase, approval>>
Verify(i) == /\ effects[i] = 1
             /\ Move(i, {"sent", "unknown"}, "verified")
Next == Revoke \/ \E i \in Ops:
          Approve(i) \/ Reserve(i) \/ Dispatch(i) \/ Commit(i) \/ Verify(i)
          \/ Move(i, {"sent"}, "unknown")
          \/ Move(i, {"new", "approved", "reserved"}, "cancelled")
Spec == Init /\ [][Next]_vars
TypeOK == /\ epoch \in 0..1
          /\ phase \in [Ops -> {"new","approved","reserved","sent","unknown","verified","cancelled"}]
          /\ approval \in [Ops -> (-1..1)]
          /\ effects \in [Ops -> 0..1]
          /\ stale \in [Ops -> BOOLEAN]
Budget == Used <= Capacity
Once == \A i \in Ops: effects[i] <= 1
Authorised == \A i \in Ops: ~stale[i]
Verified == \A i \in Ops: phase[i] = "verified" => effects[i] = 1
Cancelled == \A i \in Ops: phase[i] = "cancelled" => effects[i] = 0
=============================================================================
