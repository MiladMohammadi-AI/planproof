-------------------------- MODULE UnboundApproval --------------------------
(* Defect: an approval is treated as valid for the request, whatever its   *)
(* arguments are now.                                                      *)
EXTENDS MCRefund

FaultyApprovalMatches(r) == TRUE
============================================================================
