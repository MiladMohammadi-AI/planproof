--------------------------- MODULE ReviveRejected ---------------------------
(* Defect: Approve only asks whether the refund has run yet.  That revives *)
(* rejected requests, because the window check is gone as well.            *)
EXTENDS MCRefund

FaultyApprove(r, a) ==
    /\ status[r] \in {"pending", "rejected"}
    /\ exec[r].count = 0
    /\ MayReview(a, r)
    /\ status'   = [status EXCEPT ![r] = "approved"]
    /\ approval' = [approval EXCEPT ![r] = [by |-> a, args |-> args[r]]]
    /\ ttl'      = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<args, requester, amends, exec, spent>>
============================================================================
