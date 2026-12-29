----------------------------- MODULE AbsentCrew -----------------------------
(* Missing assumption: the crew may walk away from an isolated rig.  Then  *)
(* the lockout is never released.                                          *)
EXTENDS MCOperations

(* No operator is replaced: NoCrewSpec drops the crew fairness. *)
============================================================================
