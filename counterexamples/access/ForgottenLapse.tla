--------------------------- MODULE ForgottenLapse ---------------------------
(* Defect: nothing removes access when its lifetime ends.  No state is bad, *)
(* so only a liveness property can see it.                                 *)
EXTENDS MCAccess

FaultyLapse(r) == FALSE
============================================================================
