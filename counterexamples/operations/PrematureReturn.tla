-------------------------- MODULE PrematureReturn --------------------------
(* Defect: the rig can return to service before anybody inspected it.      *)
EXTENDS MCOperations

FaultyReturnableStates == {"work_done", "inspected"}
============================================================================
