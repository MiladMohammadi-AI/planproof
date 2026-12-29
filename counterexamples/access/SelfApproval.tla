---------------------------- MODULE SelfApproval ----------------------------
(* Defect: nobody checks that the approver is not the requester.           *)
EXTENDS MCAccess

FaultyIndependentOf(a, r) == TRUE
============================================================================
