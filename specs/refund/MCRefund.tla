------------------------------ MODULE MCRefund ------------------------------
(* Finite instance of Refund used by every TLC configuration. *)
EXTENDS Refund

MCActors == {"agent", "alice", "bob"}
MCRole   == [a \in MCActors |-> IF a = "agent" THEN "agent" ELSE "reviewer"]

(* A small refund, a sensitive one, the same amount to another payee, and  *)
(* one above the request limit.                                            *)
MCArgs == {[amount |-> 1, payee |-> "carol"],
           [amount |-> 3, payee |-> "carol"],
           [amount |-> 3, payee |-> "mallory"],
           [amount |-> 6, payee |-> "carol"]}

(* A reduced domain in which two requests still compete for one budget. *)
MCPairActors == {"agent", "alice"}
MCPairRole   == [a \in MCPairActors |-> IF a = "agent" THEN "agent" ELSE "reviewer"]
MCPairArgs   == {[amount |-> 2, payee |-> "carol"], [amount |-> 3, payee |-> "carol"]}
=============================================================================
