--------------------- MODULE ManagerApprovesRestricted ---------------------
(* Defect: any approver role is accepted, also for restricted permissions. *)
EXTENDS MCAccess

FaultyRoleMayApprove(a, p) == Role[a] \in {"manager", "security"}
============================================================================
