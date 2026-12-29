--------------------------- MODULE PermissionSwap ---------------------------
(* Defect: an approval for a harmless permission also unlocks another one. *)
EXTENDS MCAccess

FaultyApprovalMatches(r) == TRUE
============================================================================
