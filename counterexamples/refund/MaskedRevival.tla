--------------------------- MODULE MaskedRevival ---------------------------
(* Defect: a reviewer can approve a request that was already rejected.  TLC *)
(* finds NO violation: Reject also clears ttl, and Approve needs ttl > 0, so *)
(* a second guard hides the faulty one.  Kept as a lesson about redundancy. *)
EXTENDS MCRefund

FaultyReviewableStates == {"pending", "rejected"}
============================================================================
