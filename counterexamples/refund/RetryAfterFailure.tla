------------------------- MODULE RetryAfterFailure -------------------------
(* Defect: a failed refund becomes executable again and the once-only check *)
(* is gone.  A payment that failed only from our point of view is paid twice. *)
EXTENDS MCRefund

(* "Be helpful": put a failed refund back so that the agent can retry.  *)
FaultyFail(r) ==
    /\ status[r] = "executing"
    /\ status' = [status EXCEPT ![r] = "approved"]
    /\ ttl'    = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<args, requester, approval, amends, exec, spent>>

FaultyNotYetExecuted(r) == TRUE
============================================================================
