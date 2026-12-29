---------------------------- MODULE MCOperations ----------------------------
(* Finite instance of Operations used by every TLC configuration. *)
EXTENDS Operations

(* Ines is an inspector who may also request work, which is what makes     *)
(* the independence rule matter; Ivan can inspect her work.                *)
MCCrew == {"agent", "tom", "ines", "ivan", "sue"}
MCRole == [a \in MCCrew |->
              CASE a = "agent" -> "operator"
                [] a = "tom"   -> "technician"
                [] a = "sue"   -> "supervisor"
                [] OTHER       -> "inspector"]
=============================================================================
