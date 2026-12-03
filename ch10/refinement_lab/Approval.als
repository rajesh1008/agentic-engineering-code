// Optional Alloy source counterpart; not executed in this laboratory.
sig Tenant {}
sig Operation { owner: one Tenant }
sig Approval { subject: one Operation, scope: one Tenant }
sig Posting { operation: one Operation, approval: one Approval }
fact Binding {
  all p: Posting | p.approval.subject = p.operation and
                    p.approval.scope = p.operation.owner
}
assert SameTenant { all p: Posting | p.approval.scope = p.operation.owner }
assert SameOperation { all p: Posting | p.approval.subject = p.operation }
run { some Posting and #Tenant = 2 and #Operation = 2 } for 4
check SameTenant for 4
check SameOperation for 4
