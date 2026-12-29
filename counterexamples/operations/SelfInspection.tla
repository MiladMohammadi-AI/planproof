--------------------------- MODULE SelfInspection ---------------------------
(* Defect: an inspector may sign off work that they did themselves.        *)
EXTENDS MCOperations

FaultyMayInspect(a, w) == Role[a] = "inspector"
============================================================================
