-------------------------- MODULE MissingApproval --------------------------
(* Defect: execution forgets to ask whether a sensitive refund was approved. *)
EXTENDS MCRefund

FaultyAuthorised(r) == status[r] \in {"validated", "approved"}
============================================================================
