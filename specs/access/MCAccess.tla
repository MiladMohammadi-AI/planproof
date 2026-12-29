------------------------------ MODULE MCAccess ------------------------------
(* Finite instance of Access used by every TLC configuration. *)
EXTENDS Access

MCActors == {"assistant", "emma", "max", "sara", "omar"}
MCRole   == [a \in MCActors |->
                CASE a = "assistant" -> "assistant"
                  [] a = "emma"      -> "employee"
                  [] a = "max"       -> "manager"
                  [] OTHER           -> "security"]
=============================================================================
